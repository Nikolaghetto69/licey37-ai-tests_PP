from fastapi import FastAPI, Request, Form, Depends, Cookie
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse, RedirectResponse
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session
import requests
import uvicorn
from docx import Document
import uuid
import urllib3
import os
from dotenv import load_dotenv
import random

# Загружаем переменные окружения
load_dotenv()
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==========================================
# 1. БАЗА ДАННЫХ
# ==========================================
SQLALCHEMY_DATABASE_URL = "sqlite:///./licey37.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class DBTeacher(Base):
    __tablename__ = "teachers"
    id = Column(Integer, primary_key=True, index=True)
    login = Column(String, unique=True, index=True)
    password = Column(String)
    name = Column(String)


class DBTest(Base):
    __tablename__ = "tests"
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("teachers.id"))
    title = Column(String)
    content = Column(String)
    correct_answers = Column(String)
    max_score = Column(Integer)


class DBStudent(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, index=True)
    student_code = Column(String, unique=True, index=True)
    class_name = Column(String, index=True)


class DBResult(Base):
    __tablename__ = "results"
    id = Column(Integer, primary_key=True, index=True)
    test_id = Column(Integer, ForeignKey("tests.id"))
    student_id = Column(Integer, ForeignKey("students.id"))
    score = Column(Integer)
    grade = Column(Integer)
    answers_given = Column(String)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# 2. АВТОГЕНЕРАЦИЯ БАЗЫ (ДЛЯ ХОСТИНГА)
# ==========================================
db = SessionLocal()
if not db.query(DBTeacher).first():  # Если база пустая
    print("База пуста. Генерируем 7200 результатов...")
    # Учителя
    teachers = []
    teacher_data = [
        {"id": "TCHR-ENG-01", "name": "Смирнова А.И."},
        {"id": "TCHR-ENG-02", "name": "Иванов П.С."},
        {"id": "TCHR-ENG-03", "name": "Кузнецова Е.В."}
    ]
    for data in teacher_data:
        t = DBTeacher(login=data["id"], password="123", name=data["name"])
        db.add(t)
        teachers.append(t)
    db.commit()

    # Ученики (6 классов по 30 человек)
    students = []
    classes = ["7А", "7Б", "8А", "8Б", "9А", "9Б"]
    for cls in classes:
        for i in range(1, 31):
            s = DBStudent(student_code=f"{cls}-{i}", class_name=cls)
            db.add(s)
            students.append(s)
    db.commit()

    # Тесты (40 тем)
    topics = [
        "Present Simple", "Past Simple", "Future Simple", "Present Continuous", "Past Continuous",
        "Present Perfect", "Past Perfect", "Articles (A/An/The)", "Prepositions of Time", "Prepositions of Place",
        "Modal Verbs", "Conditionals", "Passive Voice", "Reported Speech",
        "Irregular Verbs", "Phrasal Verbs", "Countable/Uncountable Nouns", "Degrees of Comparison",
        "Gerunds and Infinitives", "Question Tags", "Relative Clauses", "Adverbs of Frequency",
        "Vocabulary: Family", "Vocabulary: Food", "Vocabulary: Travel", "Vocabulary: Work",
        "Vocabulary: Hobbies", "Vocabulary: Environment", "Vocabulary: Technology", "Vocabulary: Health",
        "Listening Comprehension", "Reading Comprehension", "Writing: Informal Letter", "Writing: Essay",
        "Speaking: Daily Routine", "Speaking: Future Plans", "British vs American English",
        "Idioms", "Word Formation", "Sentence Structure"
    ]
    tests = []
    for i, topic in enumerate(topics):
        content = f"1. Question on {topic}?\n A. Option 1\n B. Option 2\n C. Option 3\n D. Option 4\n E. Option 5\n"
        t = DBTest(teacher_id=teachers[i % 3].id, title=f"Test: {topic}", content=content, correct_answers="ABCDE",
                   max_score=5)
        db.add(t)
        tests.append(t)
    db.commit()

    # Результаты (7200 штук)
    for student in students:
        for test in tests:
            if student.class_name in ["8А", "9А"]:
                grade = random.choices([3, 4, 5], weights=[10, 30, 60])[0]
            elif student.class_name in ["7А", "8Б"]:
                grade = random.choices([3, 4, 5], weights=[20, 50, 30])[0]
            else:
                grade = random.choices([2, 3, 4], weights=[20, 50, 30])[0]

            score = grade if grade < 5 else 5
            r = DBResult(test_id=test.id, student_id=student.id, score=score, grade=grade, answers_given="ABCDE")
            db.add(r)
    db.commit()
    print("✅ База данных успешно заполнена 7200 результатами!")
else:
    print("База данных уже содержит информацию. Пропускаем генерацию.")

db.close()

# ==========================================
# 3. НАСТРОЙКИ И ИИ
# ==========================================
app = FastAPI()
templates = Jinja2Templates(directory="templates")
GIGACHAT_AUTH_KEY = os.getenv("GIGACHAT_AUTH_KEY")
if not GIGACHAT_AUTH_KEY:
    raise ValueError("⚠️ Ключ GIGACHAT_AUTH_KEY не найден в переменных окружения!")


def get_gigachat_token():
    auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
    headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
               "RqUID": str(uuid.uuid4()), "Authorization": f"Basic {GIGACHAT_AUTH_KEY}"}
    res = requests.post(auth_url, headers=headers, data={"scope": "GIGACHAT_API_PERS"}, verify=False)
    return res.json()["access_token"]


async def ask_ai(system_prompt, user_prompt):
    try:
        token = get_gigachat_token()
        api_url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        payload = {"model": "GigaChat",
                   "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                   "temperature": 0.3, "max_tokens": 1000}
        res = requests.post(api_url, headers=headers, json=payload, verify=False)
        return res.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"Ошибка ИИ: {e}"


# ==========================================
# 4. АВТОРИЗАЦИЯ
# ==========================================
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")


@app.post("/login/teacher", response_class=HTMLResponse)
async def login_teacher(request: Request, login: str = Form(...), password: str = Form(...),
                        db: Session = Depends(get_db)):
    teacher = db.query(DBTeacher).filter(DBTeacher.login == login, DBTeacher.password == password).first()
    if not teacher:
        return templates.TemplateResponse(request=request, name="login.html",
                                          context={"error": "Неверный логин или пароль"})

    response = RedirectResponse(url="/teacher", status_code=303)
    response.set_cookie(key="teacher_id", value=str(teacher.id))
    return response


@app.post("/login/student", response_class=HTMLResponse)
async def login_student(request: Request, student_code: str = Form(...), db: Session = Depends(get_db)):
    student = db.query(DBStudent).filter(DBStudent.student_code == student_code.upper()).first()
    if not student:
        return templates.TemplateResponse(request=request, name="login.html",
                                          context={"error": "Ученик с таким ID не найден"})

    response = RedirectResponse(url="/student", status_code=303)
    response.set_cookie(key="student_id", value=str(student.id))
    return response


@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/")
    response.delete_cookie("teacher_id")
    response.delete_cookie("student_id")
    return response


# ==========================================
# 5. КАБИНЕТ УЧИТЕЛЯ
# ==========================================
@app.get("/teacher", response_class=HTMLResponse)
async def teacher_dashboard(request: Request, teacher_id: str = Cookie(None), db: Session = Depends(get_db)):
    if not teacher_id: return RedirectResponse("/")
    teacher = db.query(DBTeacher).filter(DBTeacher.id == int(teacher_id)).first()
    tests = db.query(DBTest).filter(DBTest.teacher_id == int(teacher_id)).all()

    classes = db.query(DBStudent.class_name).join(DBResult).join(DBTest).filter(
        DBTest.teacher_id == int(teacher_id)).distinct().all()
    class_list = [c[0] for c in classes]

    return templates.TemplateResponse(request=request, name="teacher_dashboard.html",
                                      context={"teacher": teacher, "tests": tests, "classes": class_list})


@app.post("/teacher/generate")
async def generate_test(request: Request, teacher_id: str = Cookie(None), text_data: str = Form(...),
                        title: str = Form(...), db: Session = Depends(get_db)):
    if not teacher_id: return RedirectResponse("/")

    prompt = "Ты — преподаватель английского. Составь РОВНО 5 вопросов, по 5 вариантов (A,B,C,D,E). В конце напиши 'ОТВЕТЫ:' и буквы подряд."
    generated = await ask_ai(prompt, text_data)

    answers = ""
    lines = generated.split('\n')
    clean_content = []
    for line in lines:
        if "ОТВЕТЫ:" in line.upper():
            answers = "".join([c for c in line.upper().split("ОТВЕТЫ:")[1].strip() if c in "ABCDE"])
        else:
            clean_content.append(line)

    new_test = DBTest(teacher_id=int(teacher_id), title=title, content="\n".join(clean_content).strip(),
                      correct_answers=answers, max_score=len(answers))
    db.add(new_test)
    db.commit()
    return RedirectResponse("/teacher", status_code=303)


@app.get("/teacher/test/{test_id}", response_class=HTMLResponse)
async def edit_test_page(request: Request, test_id: int, teacher_id: str = Cookie(None), db: Session = Depends(get_db)):
    if not teacher_id: return RedirectResponse("/")
    test = db.query(DBTest).filter(DBTest.id == test_id, DBTest.teacher_id == int(teacher_id)).first()
    if not test: return HTMLResponse("Тест не найден", status_code=404)
    return templates.TemplateResponse(request=request, name="edit_test.html", context={"test": test})


@app.post("/teacher/test/{test_id}/edit")
async def edit_test_ai(request: Request, test_id: int, prompt: str = Form(...), teacher_id: str = Cookie(None),
                       db: Session = Depends(get_db)):
    if not teacher_id: return RedirectResponse("/")
    test = db.query(DBTest).filter(DBTest.id == test_id).first()

    sys_prompt = f"""Ты — эксперт по английскому языку. Твоя задача — переписать тест, строго следуя просьбе учителя.
Текущий текст теста:
{test.content}

ЖЕСТКИЕ ПРАВИЛА:
1. В тесте должно быть РОВНО 5 вопросов.
2. У каждого вопроса должно быть РОВНО 5 вариантов ответа (A, B, C, D, E).
3. Сделай варианты ответов реалистичными (реальные английские предложения или слова).
4. В самом конце ответа напиши строку 'ОТВЕТЫ:' и перечисли ровно 5 правильных букв подряд (например: ОТВЕТЫ: A B C D E).
5. Выведи только сам тест и строку с ответами, без лишних вступлений."""

    generated = await ask_ai(sys_prompt, prompt)

    answers = test.correct_answers
    lines = generated.split('\n')
    clean_content = []
    for line in lines:
        if "ОТВЕТЫ:" in line.upper():
            ans = "".join([c for c in line.upper().split("ОТВЕТЫ:")[1].strip() if c in "ABCDE"])
            if ans: answers = ans
        else:
            clean_content.append(line)

    test.content = "\n".join(clean_content).strip()
    test.correct_answers = answers
    test.max_score = len(answers)
    db.commit()

    return templates.TemplateResponse(request=request, name="edit_test.html", context={
        "test": test,
        "success": "Тест успешно обновлен через ИИ!"
    })


# ==========================================
# 6. АНАЛИТИКА (КЛАССЫ И УЧЕНИКИ)
# ==========================================
@app.get("/teacher/analytics/{class_name}", response_class=HTMLResponse)
async def class_analytics(request: Request, class_name: str, teacher_id: str = Cookie(None),
                          db: Session = Depends(get_db)):
    if not teacher_id: return RedirectResponse("/")
    tests = db.query(DBTest).filter(DBTest.teacher_id == int(teacher_id)).all()
    test_ids = [t.id for t in tests]
    students = db.query(DBStudent).filter(DBStudent.class_name == class_name).all()

    student_stats = []
    for student in students:
        results = db.query(DBResult).filter(DBResult.student_id == student.id, DBResult.test_id.in_(test_ids)).all()
        if results:
            avg_grade = sum([r.grade for r in results]) / len(results)
            avg_score = sum([r.score for r in results]) / len(results)
            student_stats.append(
                {"student": student, "avg_grade": round(avg_grade, 1), "avg_score": round(avg_score, 1),
                 "count": len(results)})

    return templates.TemplateResponse(request=request, name="class_analytics.html",
                                      context={"class_name": class_name, "student_stats": student_stats,
                                               "class_avg": 4.0, "ai_advice": "Анализ успеваемости класса в процессе."})


@app.get("/teacher/student/{student_id}", response_class=HTMLResponse)
async def student_analytics(request: Request, student_id: int, teacher_id: str = Cookie(None),
                            db: Session = Depends(get_db)):
    if not teacher_id: return RedirectResponse("/")
    student = db.query(DBStudent).filter(DBStudent.id == student_id).first()

    results = db.query(DBResult, DBTest.title).join(DBTest).filter(
        DBResult.student_id == student_id
    ).all()

    ai_advice = ""
    if results:
        history = ", ".join([f"{r[1]}: {r[0].grade}" for r in results])
        ai_advice = await ask_ai("Ты — репетитор.",
                                 f"Ученик {student.student_code} имеет оценки: {history}. Дай краткий совет (до 3 предложений).")
    else:
        ai_advice = "Ученик еще не проходил тесты."

    return templates.TemplateResponse(request=request, name="student_analytics.html",
                                      context={"student": student, "results": results, "ai_advice": ai_advice})


# ==========================================
# 7. КАБИНЕТ УЧЕНИКА
# ==========================================
@app.get("/student", response_class=HTMLResponse)
async def student_dashboard(request: Request, student_id: str = Cookie(None), db: Session = Depends(get_db)):
    if not student_id: return RedirectResponse("/")
    student = db.query(DBStudent).filter(DBStudent.id == int(student_id)).first()
    results = db.query(DBResult, DBTest.title).join(DBTest).filter(DBResult.student_id == int(student_id)).all()
    return templates.TemplateResponse(request=request, name="student_dashboard.html",
                                      context={"student": student, "results": results})


@app.post("/student/submit")
async def student_submit(request: Request, test_id: int = Form(...), student_answers: str = Form(...),
                         student_id: str = Cookie(None), db: Session = Depends(get_db)):
    if not student_id: return RedirectResponse("/")
    test = db.query(DBTest).filter(DBTest.id == test_id).first()
    if not test: return HTMLResponse("Тест не найден", status_code=404)

    student = db.query(DBStudent).filter(DBStudent.id == int(student_id)).first()
    correct = test.correct_answers.replace(" ", "").upper()
    student_ans = student_answers.replace(" ", "").upper()

    if len(student_ans) != len(correct):
        return HTMLResponse(f"Ошибка: введите {len(correct)} ответов.", status_code=400)

    score = sum(1 for i in range(len(correct)) if student_ans[i] == correct[i])
    grade = 5 if (score / len(correct)) * 100 >= 80 else 4 if (score / len(correct)) * 100 >= 60 else 3 if (score / len(
        correct)) * 100 >= 40 else 2

    existing = db.query(DBResult).filter(DBResult.test_id == test.id, DBResult.student_id == student.id).first()
    if existing:
        existing.score = score
        existing.grade = grade
        existing.answers_given = student_ans
    else:
        db.add(DBResult(test_id=test.id, student_id=student.id, score=score, grade=grade, answers_given=student_ans))
    db.commit()
    return RedirectResponse("/student", status_code=303)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))