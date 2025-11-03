from pathlib import Path
from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlmodel import select
from app.models import Task
from app.db import init_db, get_session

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

def query_tasks_by_status(session, status: str):
    if status not in {"all", "pending", "done"}:
        status = "all"
    q = select(Task)
    if status == "pending":
        q = q.where(Task.is_done == False)
    elif status == "done":
        q = q.where(Task.is_done == True)

    q = q.order_by(Task.is_done.asc(), Task.created_at.desc())
    tasks = session.exec(q).all()
    return tasks, status

@app.get("/", response_class=HTMLResponse)
def home(request: Request, 
         session=Depends(get_session), 
         status: str = "all",
    ):

    tasks, status = query_tasks_by_status(session, status)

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
            "counts": {
                "all": total_count,
                "pending": pending_count,
                "done": done_count,
            },
        },
    )


@app.post("/tasks")
def create_task(
    request: Request,
    title: str = Form(...), 
    description: str = Form(None),
    status: str = Form("all"),
    session=Depends(get_session),
    ):

    clean_title = (title or "").strip()
    clean_desc = ((description or "").strip()) or None

    if not clean_title:
        tasks, status = query_tasks_by_status(session, status)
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
                "counts": {"all": total_count, "pending": pending_count, "done": done_count,},
                "error": "Ο τίτλος είναι υποχρεωτικός.",
            },
            status_code=400,
        )
    
    t = Task(title=clean_title, description=clean_desc)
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
    
    t.title = clean_title
    t.description = clean_description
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