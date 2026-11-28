from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import random
from main import Base, DBTeacher, DBStudent, DBTest, DBResult

# Подключаемся к базе
engine = create_engine("sqlite:///./licey37.db")
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

print("Очистка старых данных...")
db.query(DBResult).delete()
db.query(DBTest).delete()
db.query(DBStudent).delete()
db.query(DBTeacher).delete()
db.commit()

# ==========================================
# 1. СОЗДАНИЕ УЧИТЕЛЕЙ
# ==========================================
print("1. Создание учителей...")
teachers = []
teacher_data = [
    {"id": "TCHR-ENG-01", "name": "Смирнова А.И."},
    {"id": "TCHR-ENG-02", "name": "Иванов П.С."},
    {"id": "TCHR-ENG-03", "name": "Кузнецова Е.В."}
]

for data in teacher_data:
    teacher = DBTeacher(login=data["id"], password="123", name=data["name"])
    db.add(teacher)
    teachers.append(teacher)
db.commit()

# ==========================================
# 2. СОЗДАНИЕ УЧЕНИКОВ
# ==========================================
print("2. Создание учеников (7-9 классы)...")
students = []
classes = ["7А", "7Б", "8А", "8Б", "9А", "9Б"]
for cls in classes:
    for i in range(1, 31):  # 30 учеников в классе
        student_code = f"{cls}-{i}"
        student = DBStudent(student_code=student_code, class_name=cls)
        db.add(student)
        students.append(student)
db.commit()

# ==========================================
# 3. СОЗДАНИЕ ТЕСТОВ (ПОЛНОЦЕННЫЕ 5 ВОПРОСОВ)
# ==========================================
print("3. Создание тестов по английскому языку...")
topics = [
    "Present Simple", "Past Simple", "Future Simple", "Present Continuous", "Past Continuous",
    "Present Perfect", "Past Perfect", "Articles (A/An/The)", "Prepositions of Time", "Prepositions of Place",
    "Modal Verbs (Can, Must, Should)", "Conditionals (Type 1, 2, 3)", "Passive Voice", "Reported Speech",
    "Irregular Verbs", "Phrasal Verbs", "Countable/Uncountable Nouns", "Degrees of Comparison",
    "Gerunds and Infinitives", "Question Tags", "Relative Clauses", "Adverbs of Frequency",
    "Vocabulary: Family", "Vocabulary: Food", "Vocabulary: Travel", "Vocabulary: Work",
    "Vocabulary: Hobbies", "Vocabulary: Environment", "Vocabulary: Technology", "Vocabulary: Health",
    "Listening Comprehension", "Reading Comprehension", "Writing: Informal Letter", "Writing: Essay",
    "Speaking: Daily Routine", "Speaking: Future Plans", "British vs American English",
    "Idioms and Expressions", "Word Formation", "Sentence Structure"
]

tests = []
for i, topic in enumerate(topics):
    teacher = teachers[i % 3]

    # Генерируем полноценные 5 вопросов для каждого теста
    content = f"Тема теста: {topic}\n\n"
    for q in range(1, 6):
        content += f"{q}. Choose the correct option for '{topic}' (Sentence {q}):\n"
        content += f"   A. Variant A for sentence {q}\n"
        content += f"   B. Variant B for sentence {q}\n"
        content += f"   C. Variant C for sentence {q}\n"
        content += f"   D. Variant D for sentence {q}\n"
        content += f"   E. Variant E for sentence {q}\n\n"

    # Правильные ответы (для каждого вопроса случайная буква)
    correct_answers = "".join(random.choices(["A", "B", "C", "D", "E"], k=5))

    test = DBTest(
        teacher_id=teacher.id,
        title=f"Test: {topic}",
        content=content.strip(),
        correct_answers=correct_answers,
        max_score=5
    )
    db.add(test)
    tests.append(test)
db.commit()

# ==========================================
# 4. ГЕНЕРАЦИЯ РЕЗУЛЬТАТОВ
# ==========================================
print("4. Генерация результатов (это займет несколько секунд)...")
for student in students:
    for test in tests:
        # Имитируем успеваемость в зависимости от класса
        if student.class_name in ["8А", "9А"]:
            grade = random.choices([3, 4, 5], weights=[10, 30, 60])[0]
        elif student.class_name in ["7А", "8Б"]:
            grade = random.choices([3, 4, 5], weights=[20, 50, 30])[0]
        else:
            grade = random.choices([2, 3, 4], weights=[20, 50, 30])[0]

        if grade == 5:
            score = 5
        elif grade == 4:
            score = 4
        elif grade == 3:
            score = 3
        else:
            score = 2

        result = DBResult(
            test_id=test.id,
            student_id=student.id,
            score=score,
            grade=grade,
            answers_given="ABCDE"  # Заглушка для ответов
        )
        db.add(result)

db.commit()
print(f"✅ Успешно создано:")
print(f" - {len(teachers)} учителей")
print(f" - {len(students)} учеников")
print(f" - {len(tests)} тестов (по 5 полных вопросов в каждом)")
print(f" - {len(students) * len(tests)} результатов")
print("\nВсе готово! Запускайте python main.py")