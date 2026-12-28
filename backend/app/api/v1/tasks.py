import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlmodel import Session, select

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.project import Project
from app.models.task import (
    Task,
    TaskCreate,
    TaskPauseRequest,
    TaskReorderRequest,
    TaskResponse,
    TaskUpdate,
)
from app.models.focus import FocusSession

router = APIRouter(prefix="/tasks", tags=["Tasks"])


from collections import defaultdict


def _batch_calculate_task_stats(db: Session, tasks: list[Task]) -> list[TaskResponse]:
    if not tasks:
        return []

    task_ids = [t.id for t in tasks]
    sessions = db.exec(
        select(FocusSession).where(
            FocusSession.task_id.in_(task_ids),  # type: ignore
            FocusSession.is_deleted == False,
            FocusSession.status == "completed"
        )
    ).all()

    sessions_by_task: dict[uuid.UUID, list[FocusSession]] = defaultdict(list)
    for s in sessions:
        sessions_by_task[s.task_id].append(s)

    responses: list[TaskResponse] = []
    for task in tasks:
        task_sessions = sessions_by_task.get(task.id, [])
        session_count = len(task_sessions)
        total_seconds = sum(s.actual_focus_seconds or (s.duration_minutes * 60) for s in task_sessions)
        total_focus_minutes = total_seconds // 60

        responses.append(
            TaskResponse(
                id=task.id,
                user_id=task.user_id,
                project_id=task.project_id,
                title=task.title,
                description=task.description,
                status=task.status,
                priority=task.priority,
                estimated_minutes=task.estimated_minutes,
                order_index=task.order_index,
                completed_at=task.completed_at,
                is_deleted=task.is_deleted,
                deleted_at=task.deleted_at,
                created_at=task.created_at,
                updated_at=task.updated_at,
                total_focus_minutes=total_focus_minutes,
                focus_session_count=session_count,
            )
        )
    return responses


def _calculate_task_stats(db: Session, task: Task) -> TaskResponse:
    return _batch_calculate_task_stats(db, [task])[0]


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task (standalone or under a project)"
)
def create_task(
    task_in: TaskCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    x_idempotency_key: Annotated[
        Optional[str],
        Header(
            alias="X-Idempotency-Key",
            description="Optional UUID idempotency key for safe offline retry",
        ),
    ] = None,
) -> TaskResponse:
    parsed_id: Optional[uuid.UUID] = None
    if x_idempotency_key:
        try:
            parsed_id = uuid.UUID(x_idempotency_key)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Idempotency-Key format. Must be a valid UUID string."
            )
        existing_task = db.get(Task, parsed_id)
        if existing_task:
            if existing_task.user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Idempotency key collision with another user's task"
                )
            return _calculate_task_stats(db, existing_task)

    # If project_id is specified, verify ownership
    if task_in.project_id is not None:
        project = db.get(Project, task_in.project_id)
        if not project or project.user_id != current_user.id or project.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found"
            )

    # If parent_task_id is specified, verify ownership and that it belongs to same project
    if task_in.parent_task_id is not None:
        parent_task = db.get(Task, task_in.parent_task_id)
        if not parent_task or parent_task.user_id != current_user.id or parent_task.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Parent task not found"
            )
        if task_in.project_id is not None and parent_task.project_id != task_in.project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Parent task must belong to the same project"
            )

    now = datetime.now(timezone.utc)
    task = Task(
        id=parsed_id or uuid.uuid4(),
        user_id=current_user.id,
        project_id=task_in.project_id,
        parent_task_id=task_in.parent_task_id,
        title=task_in.title,
        description=task_in.description,
        status="todo",
        priority=task_in.priority or "medium",
        estimated_minutes=task_in.estimated_minutes or 25,
        order_index=task_in.order_index or 0,
        is_deleted=False,
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    return _calculate_task_stats(db, task)


@router.get(
    "",
    response_model=list[TaskResponse],
    summary="List tasks for authenticated user with delta sync support"
)
def list_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    project_id: Optional[uuid.UUID] = Query(None, description="Filter by project ID"),
    parent_task_id: Optional[uuid.UUID] = Query(None, description="Filter by parent task ID"),
    standalone: Optional[bool] = Query(None, description="Filter only standalone tasks without project"),
    status: Optional[str] = Query(None, description="Filter by status: todo, in_progress, paused, completed, cancelled"),
    priority: Optional[str] = Query(None, description="Filter by priority: low, medium, high, urgent"),
    updated_after: Optional[datetime] = Query(None, description="ISO-8601 timestamp for delta sync"),
    include_deleted: Optional[bool] = Query(None, description="Include soft-deleted items (defaults to True if updated_after is set, False otherwise)"),
    limit: Optional[int] = Query(None, ge=1, le=100, description="Max number of tasks to return"),
    offset: Optional[int] = Query(None, ge=0, description="Number of tasks to skip"),
) -> list[TaskResponse]:
    query = select(Task).where(Task.user_id == current_user.id)

    if updated_after is not None:
        query = query.where(Task.updated_at >= updated_after)
        should_include_deleted = True if include_deleted is None else include_deleted
    else:
        should_include_deleted = False if include_deleted is None else include_deleted

    if not should_include_deleted:
        query = query.where(Task.is_deleted == False)

    if project_id is not None:
        query = query.where(Task.project_id == project_id)
    elif standalone is True:
        query = query.where(Task.project_id == None) # noqa: E711

    if parent_task_id is not None:
        query = query.where(Task.parent_task_id == parent_task_id)

    if status:
        query = query.where(Task.status == status)
    if priority:
        query = query.where(Task.priority == priority)

    query = query.order_by(Task.order_index.asc(), Task.updated_at.desc()) # type: ignore

    if offset is not None:
        query = query.offset(offset)
    if limit is not None:
        query = query.limit(limit)

    tasks = db.exec(query).all()
    return _batch_calculate_task_stats(db, list(tasks))


@router.patch(
    "/reorder",
    response_model=list[TaskResponse],
    summary="Bulk reorder task backlog positions"
)
def reorder_tasks(
    reorder_in: TaskReorderRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[TaskResponse]:
    updated_tasks: list[Task] = []
    now = datetime.now(timezone.utc)
    for item in reorder_in.items:
        task = db.get(Task, item.task_id)
        if task and task.user_id == current_user.id and not task.is_deleted:
            task.order_index = item.order_index
            task.updated_at = now
            db.add(task)
            updated_tasks.append(task)

    db.commit()
    return _batch_calculate_task_stats(db, updated_tasks)


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get task details"
)
def get_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    task = db.get(Task, task_id)
    if not task or task.user_id != current_user.id or task.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    return _calculate_task_stats(db, task)


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update task details or status (Idempotent)"
)
def update_task(
    task_id: uuid.UUID,
    task_update: TaskUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    task = db.get(Task, task_id)
    if not task or task.user_id != current_user.id or task.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    # Check project ownership if moving to another project
    if task_update.project_id is not None:
        project = db.get(Project, task_update.project_id)
        if not project or project.user_id != current_user.id or project.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target project not found"
            )
        task.project_id = task_update.project_id

    # Handle parent_task_id change
    if task_update.parent_task_id is not None:
        # If setting a new parent, verify it belongs to same project or is null
        if task_update.project_id is not None:
            new_parent = db.get(Task, task_update.parent_task_id)
            if not new_parent or new_parent.user_id != current_user.id or new_parent.is_deleted or new_parent.project_id != task_update.project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Parent task must belong to the same project or be null"
                )

    if task_update.project_id is not None:
        project = db.get(Project, task_update.project_id)
        if not project or project.user_id != current_user.id or project.is_deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target project not found"
            )
        task.project_id = task_update.project_id

    if task_update.title is not None:
        task.title = task_update.title
    if task_update.description is not None:
        task.description = task_update.description
    if task_update.priority is not None:
        task.priority = task_update.priority
    if task_update.estimated_minutes is not None:
        task.estimated_minutes = task_update.estimated_minutes
    if task_update.order_index is not None:
        task.order_index = task_update.order_index

    # Idempotent status handling
    if task_update.status is not None:
        if task_update.status == "completed":
            task.status = "completed"
            if not task.completed_at:
                task.completed_at = datetime.now(timezone.utc)
        else:
            task.status = "todo"
            task.completed_at = None

    task.updated_at = datetime.now(timezone.utc)
    db.add(task)
    db.commit()
    db.refresh(task)

    return _calculate_task_stats(db, task)


@router.post(
    "/{task_id}/pause",
    response_model=TaskResponse,
    summary="Pause a task (Idempotent)"
)
def pause_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    pause_in: Optional[TaskPauseRequest] = None,
) -> TaskResponse:
    task = db.get(Task, task_id)
    if not task or task.user_id != current_user.id or task.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    now = datetime.now(timezone.utc)

    # If there is an active focus session for this task, pause it
    active_session = db.exec(
        select(FocusSession).where(
            FocusSession.user_id == current_user.id,
            FocusSession.task_id == task_id,
            FocusSession.is_deleted == False,
            FocusSession.status == "active"
        )
    ).first()
    if active_session:
        active_session.status = "paused"
        if pause_in and pause_in.actual_focus_seconds is not None:
            active_session.actual_focus_seconds = max(0, pause_in.actual_focus_seconds)
        elif active_session.started_at:
            elapsed = int((now - active_session.started_at).total_seconds())
            active_session.actual_focus_seconds = (active_session.actual_focus_seconds or 0) + max(0, elapsed)
        active_session.updated_at = now
        db.add(active_session)

    db.commit()
    db.refresh(task)
    return _calculate_task_stats(db, task)


@router.post(
    "/{task_id}/resume",
    response_model=TaskResponse,
    summary="Resume a paused task (Idempotent)"
)
def resume_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TaskResponse:
    task = db.get(Task, task_id)
    if not task or task.user_id != current_user.id or task.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    now = datetime.now(timezone.utc)

    paused_session = db.exec(
        select(FocusSession).where(
            FocusSession.user_id == current_user.id,
            FocusSession.task_id == task_id,
            FocusSession.is_deleted == False,
            FocusSession.status == "paused"
        )
    ).first()
    if paused_session:
        paused_session.status = "active"
        paused_session.started_at = now
        paused_session.updated_at = now
        db.add(paused_session)

    db.commit()
    db.refresh(task)
    return _calculate_task_stats(db, task)


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft delete a task"
)
def delete_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    task = db.get(Task, task_id)
    if not task or task.user_id != current_user.id or task.is_deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    now = datetime.now(timezone.utc)
    task.is_deleted = True
    task.deleted_at = now
    task.updated_at = now
    db.add(task)

    sessions = db.exec(select(FocusSession).where(FocusSession.task_id == task_id, FocusSession.is_deleted == False)).all()
    for s in sessions:
        s.is_deleted = True
        s.deleted_at = now
        s.updated_at = now
        db.add(s)

    db.commit()
    return None

