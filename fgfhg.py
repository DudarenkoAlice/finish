import json
from datetime import date, timedelta

class UserCharacter:
    def __init__(self, username="Hero123", level=1, experience=0, skills=None):
        self.username = username
        self.level = level
        self.experience = max(0, experience)
        self.skills = skills or {"Спорт": 1, "Интеллект": 1, "Быт": 1}

    def add_xp(self, amount, category):
        self.experience += amount
        if category in self.skills:
            self.skills[category] += 1
        threshold = self.level * 100
        if self.experience >= threshold:
            self.level += 1
            return True
        return False

    def deduct_xp(self, amount):
        actual = min(amount, self.experience)
        self.experience -= actual
        return actual

    def to_dict(self):
        return {"username": self.username, "level": self.level,
                "experience": self.experience, "skills": self.skills}

class Habit:
    def __init__(self, title, description, category, schedule_type, schedule_days=None):
        self.title = title
        self.description = description
        self.category = category
        self.schedule_type = schedule_type  #("everyday" - каждый день, "custom" - по выбранным дням недели
        self.schedule_days = schedule_days or []
        self.creation_date = date.today()
        self.dates_completed = []
        self.current_streak = 0
        self.max_streak = 0

    def check_in(self, check_date=None):
        check_date = check_date or date.today()

        # Проверка, расчётный ли это день
        if self.schedule_type == "everyday":
            is_valid = True
        elif self.schedule_type == "custom":
            is_valid = check_date.weekday() in self.schedule_days
        else:
            return False

        if not is_valid or check_date in self.dates_completed:
            return False

        self.dates_completed.append(check_date)

        # Простой пересчёт страйка: идём по датам и считаем подряд идущие расчётные дни
        sorted_dates = sorted(self.dates_completed)
        streak = 0
        for d in sorted_dates:
            if streak == 0:
                streak = 1
                prev = d
                continue

            delta = (d - prev).days
            ok = False
            if self.schedule_type == "everyday":
                ok = delta == 1
            elif self.schedule_type == "custom":
                ok = True
                cur = prev + timedelta(days=1)
                while cur < d:
                    if cur.weekday() in self.schedule_days and cur not in self.dates_completed:
                        ok = False
                        break
                    cur += timedelta(days=1)
            if ok:
                streak += 1
            else:
                streak = 1  # сброс и старт с текущего дня
            prev = d

        self.current_streak = streak
        new_record = self.current_streak > self.max_streak
        if new_record:
            self.max_streak = self.current_streak
        return new_record

    def to_dict(self):
        return {
            "title": self.title, "description": self.description, "category": self.category,
            "schedule_type": self.schedule_type, "schedule_days": self.schedule_days,
            "creation_date": self.creation_date.isoformat(),
            "current_streak": self.current_streak, "max_streak": self.max_streak,
            "dates_completed": [d.isoformat() for d in self.dates_completed]
        }


class HabitManager:
    def __init__(self, user):
        self.user = user
        self.habits = []

    def add_habit(self, title, description, category, schedule_type, schedule_days=None):
        habit = Habit(title, description, category, schedule_type, schedule_days)
        self.habits.append(habit)
        return habit

    def delete_habit(self, title):
        for i, h in enumerate(self.habits):
            if h.title == title:
                del self.habits[i]
                return True
        return False

    def complete_habit(self, title):
        habit = next((h for h in self.habits if h.title == title), None)
        if not habit:
            return {"success": False, "message": "Привычка не найдена"}

        new_record = habit.check_in()
        xp = 20 + (10 if new_record else 0)
        level_up = self.user.add_xp(xp, habit.category)

        return {
            "success": True, "message": f"Привычка '{title}' выполнена!",
            "xp_gained": xp, "new_record": new_record, "level_up": level_up,
            "current_streak": habit.current_streak, "max_streak": habit.max_streak
        }

    def update_streaks_and_penalties(self):
        logs = []
        today = date.today()
        for habit in self.habits:
            missed_day = None
            if habit.schedule_type == "everyday":
                if not habit.dates_completed:
                    missed_day = today
                else:
                    last = max(habit.dates_completed)
                    if (today - last).days >= 2:
                        missed_day = last
            elif habit.schedule_type == "custom":
                # Ищем последний расчётный день до сегодня
                d = today - timedelta(days=1)
                while d >= habit.creation_date:
                    if d.weekday() in habit.schedule_days:
                        if d not in habit.dates_completed:
                            missed_day = d
                        break
                    d -= timedelta(days=1)

            if missed_day:
                habit.current_streak = 0
                penalty = self.user.deduct_xp(15)
                logs.append(f"Привычка [{habit.title}] прервана! Пропущен расчётный день {missed_day.strftime('%A')}. Штраф: {penalty} XP.")
        return logs

    def get_weekly_progress_grid(self, title):
        habit = next((h for h in self.habits if h.title == title), None)
        if not habit:
            return []
        today = date.today()
        return [
            {"date": (today - timedelta(days=i)).isoformat(),
             "weekday": (today - timedelta(days=i)).strftime("%a"),
             "completed": (today - timedelta(days=i)) in habit.dates_completed}
            for i in range(6, -1, -1)
        ]

    def to_dict(self):
        return {"user": self.user.to_dict(), "habits": [h.to_dict() for h in self.habits]}

    @classmethod
    def from_dict(cls, data):
        user = UserCharacter(**data["user"])
        manager = cls(user)
        for h in data.get("habits", []):
            habit = Habit(
                h["title"], h["description"], h["category"],
                h["schedule_type"], h.get("schedule_days")
            )
            habit.creation_date = date.fromisoformat(h["creation_date"])
            habit.dates_completed = [date.fromisoformat(d) for d in h.get("dates_completed", [])]
            habit.current_streak = h.get("current_streak", 0)
            habit.max_streak = h.get("max_streak", 0)
            manager.habits.append(habit)
        return manager


#CLI и работа с файлом

def load_manager(path="habits.json"):
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return HabitManager.from_dict(data)
    except FileNotFoundError:
        return HabitManager(UserCharacter())

def save_manager(manager, path="habits.json"):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(manager.to_dict(), f, ensure_ascii=False, indent=2)

def main():
    manager = load_manager()
    logs = manager.update_streaks_and_penalties()
    for log in logs:
        print(log)

    while True:
        print("\n=== HABIT HERO ===")
        print("1. Профиль и привычки")
        print("2. Отметить выполнение")
        print("3. Создать привычку")
        print("4. Удалить привычку")
        print("5. Выход")

        choice = input("Выберите действие: ").strip()

        try:
            if choice == "1":
                u = manager.user
                print(f"\nИгрок: {u.username}, уровень: {u.level}, опыт: {u.experience}")
                print("Навыки:", u.skills)
                if manager.habits:
                    for i, h in enumerate(manager.habits, 1):
                        print(f"{i}. {h.title} | {h.category} | страйк: {h.current_streak} (рекорд: {h.max_streak})")
                else:
                    print("Привычек нет.")

            elif choice == "2":
                for i, h in enumerate(manager.habits, 1):
                    print(f"{i}. {h.title}")
                idx = int(input("Номер привычки: "))
                if 1 <= idx <= len(manager.habits):
                    res = manager.complete_habit(manager.habits[idx-1].title)
                    print(res["message"])
                    if res.get("level_up"):
                        print("🎉 LEVEL UP!")
                else:
                    print("Неверный номер.")

            elif choice == "3":
                title = input("Название: ").strip()
                desc = input("Описание: ").strip()
                cat = input("Категория (Спорт/Интеллект/Быт): ").strip()
                sched = input("Тип (everyday/custom): ").strip().lower()
                days = []
                if sched == "custom":
                    days = [int(x) for x in input("Дни (0–6 через пробел): ").split() if x.isdigit()]
                manager.add_habit(title, desc, cat, sched, days)
                print("Привычка добавлена.")

            elif choice == "4":
                for i, h in enumerate(manager.habits, 1):
                    print(f"{i}. {h.title}")
                idx = int(input("Номер для удаления: "))
                if 1 <= idx <= len(manager.habits):
                    ok = manager.delete_habit(manager.habits[idx-1].title)
                    print("Удалено." if ok else "Не найдено.")
                else:
                    print("Неверный номер.")

            elif choice == "5":
                save_manager(manager)
                print("Сохранено. До свидания!")
                break
            else:
                print("Неверная команда.")
        except ValueError:
            print("Пожалуйста, вводите корректные данные.")
        except Exception as e:
            print(f"Ошибка: {e}")

if __name__ == "__main__":
    main()
