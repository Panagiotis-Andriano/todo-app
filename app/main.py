from pathlib import Path
from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlmodel import select, text
from app.models import Task
from app.db import init_db, get_session
from datetime import date, datetime, timedelta
from sqlalchemy import or_
import csv
from io import StringIO

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="Todo App")

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

@app.on_event("startup")
def on_startup() -> None:
    init_db()

def redirect_back(request: Request, fallback: str="/")->RedirectResponse:
    ref = request.headers.get("referer") or request.headers.get("referrer")
    return RedirectResponse(url=(ref or fallback), status_code=303)

def query_tasks_by_status(session, status: str, due: str = "all", q: str | None = None):
    if status not in {"all", "pending", "done"}:
        status = "all"
    if due not in {"all", "today", "week", "overdue", "none"}:
        due = "all"
    q_norm = (q or "").strip() or None
    
    qy = select(Task)
    if status == "pending":
        qy = qy.where(Task.is_done == False)
    elif status == "done":
        qy = qy.where(Task.is_done == True)

    today = date.today()
    if due == "today":
        qy = qy.where(Task.due_date == today)
    elif due == "week":
        monday = today - timedelta(days=today.weekday())
        sunday = monday + timedelta(days=6)
        qy = qy.where(Task.due_date >= monday, Task.due_date <= sunday)
    elif due == "overdue":
        qy = qy.where(Task.is_done == False, Task.due_date < today)
    elif due == "none":
        qy = qy.where(Task.due_date.is_(None))
    
    if q_norm:
        qy = qy.where(
            or_(
                Task.title.contains(q_norm),
                Task.description.contains(q_norm)
            )
        )

    qy = qy.order_by(
        Task.is_done.asc(),
        text("CASE WHEN due_date IS NULL THEN 1 ELSE 0 END ASC"),
        Task.due_date.asc(),
        Task.priority.desc(), 
        Task.created_at.desc(),
        )
    tasks = session.exec(qy).all()
    return tasks, status, due, q_norm

@app.get("/", response_class=HTMLResponse)
def home(request: Request, 
         session=Depends(get_session), 
         status: str = "all",
         due: str = "all",
         q: str | None = None,
    ):

   
    tasks, status, due, q_norm = query_tasks_by_status(session, status, due, q)

    total_count = session.exec(select(Task)).all().__len__()
    pending_count = session.exec(select(Task).where(Task.is_done == False)).all().__len__()
    done_count = session.exec(select(Task).where(Task.is_done == True)).all().__len__()
    now = datetime.utcnow()
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)

    due_counts = {
        "today": session.exec(select(Task).where(Task.due_date == today)).all().__len__(),
        "week": session.exec(select(Task).where(Task.due_date >= monday, Task.due_date <= sunday)).all().__len__(),
        "overdue": session.exec(select(Task).where(Task.is_done == False, Task.due_date < today)).all().__len__(),
        "none": session.exec(select(Task).where(Task.due_date.is_(None))).all().__len__(),
    }

    return templates.TemplateResponse(
        "index.html", 
        {
            "request": request, 
            "title": "Todo App",
            "tasks": tasks,
            "status": status,
            "due": due,
            "q": q_norm,
            "counts": {
                "all": total_count,
                "pending": pending_count,
                "done": done_count,
            },
            "due_counts": due_counts,
            "now": now,
        },
    )


@app.post("/tasks")
def create_task(
    request: Request,
    title: str = Form(...), 
    description: str = Form(None),
    due_date: str = Form(None),
    priority: int = Form(2),
    status: str = Form("all"),
    due: str = Form("all"),
    q: str = Form(None),
    session=Depends(get_session),
    ):

    clean_title = (title or "").strip()
    clean_desc = ((description or "").strip()) or None

    if not clean_title:
        tasks, status, due, q_norm = query_tasks_by_status(session, status, due, q)
        total_count = session.exec(select(Task)).all().__len__()
        pending_count = session.exec(select(Task).where(Task.is_done == False)).all().__len__()
        done_count = session.exec(select(Task).where(Task.is_done == True)).all().__len__()

        return templates.TemplateResponse(
            "index.html",
            {
                "request": request, 
                "title": "Todo App",
                "tasks": tasks,
                "status": status,
                "due": due,
                "q": q_norm,
                "counts": {"all": total_count, "pending": pending_count, "done": done_count,},
                "error": "Ο τίτλος είναι υποχρεωτικός.",
            },
            status_code=400,
        )
    parsed_due = None
    if due_date:
        try:
            parsed_due = date.fromisoformat(due_date)
        except:
            parsed_due = None

    prio = priority
    if prio not in(1, 2, 3):
        prio = 2
    
    t = Task(title=clean_title, description=clean_desc, due_date=parsed_due, priority=prio)
    session.add(t)
    session.commit()
    session.refresh(t)
    return redirect_back(request)
    


@app.post("/tasks/{task_id}/toggle")
def toggle_task(task_id: int, request: Request, session=Depends(get_session)):
    task = session.get(Task, task_id)

    if task:
        task.is_done = not task.is_done
        session.add(task)
        session.commit()
        session.refresh(task)
        return redirect_back(request)

@app.post("/tasks/{task_id}/delete")
def delete_task(task_id: int, request: Request, session=Depends(get_session)):
    task = session.get(Task, task_id)

    if task:
        session.delete(task)
        session.commit()
        return redirect_back(request)

@app.get("/tasks/{task_id}/edit", response_class=HTMLResponse)
def edit_task_partial(task_id: int, request: Request, session=Depends(get_session)):
    t = session.get(Task, task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return templates.TemplateResponse(
            "partials/task_edit_form.html",
            {"request": request, "t": t},
    )

@app.post("/tasks/{task_id}/update", response_class=HTMLResponse)
def update_task_partial(
    task_id: int,
    request: Request,
    title: str = Form(...),
    description: str = Form(None),
    due_date: str = Form(None),
    priority: int = Form(2),
    session=Depends(get_session),
):
    t = session.get(Task, task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    
    clean_title = (title or "").strip()
    clean_description = ((description or "").strip()) or None

    if not clean_title:
        t.title = t.title
        return templates.TemplateResponse(
            "partials/task_edit_form.html",
            {"request": request, "t": t, "error": "Ο τίτλος είναι υποχρεωτικός."},
            status_code=400,
        )
    
    parsed_due = None
    if due_date:
        try:
            parsed_due = date.fromisoformat(due_date)
        except ValueError:
            parsed_due = None

    prio = priority if priority in (1, 2, 3) else 2
    
    t.title = clean_title
    t.description = clean_description
    t.due_date = parsed_due
    t.priority = prio
    session.add(t)
    session.commit()
    session.refresh(t)
    return templates.TemplateResponse(
            "partials/task_row.html",
            {"request": request, "t": t},
    )


@app.get("/tasks/{task_id}/row", response_class=HTMLResponse)
def get_task_row_partial(task_id: int, request: Request, session=Depends(get_session)):

    t = session.get(Task, task_id)
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return templates.TemplateResponse(
        "partials/task_row.html",
        {"request": request, "t": t}
    )

@app.get("/export", response_class=StreamingResponse)
def export_csv(
    session=Depends(get_session),
    status: str = "all",
    due: str = "all",
    q: str | None = None,
):
    tasks, status, due, q_norm = query_tasks_by_status(session, status, due, q)

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Title", "Description", "Due date", "Priority", "Status", "Created at"])
    for t in tasks:
        writer.writerow([
            t.title,
            t.description or "",
            t.due_date.isoformat() if t.due_date else "",
            {1:"Low",2:"Medium",3:"High"}[t.priority],
            "Done" if t.is_done else "Pending",
            t.created_at.strftime("%Y-%m-%d %H:%M"),
        ])
    output.seek(0)

    headers = {"Content-Disposition": f"attachment; filename=tasks_{status}_{due}.csv"}
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers=headers)