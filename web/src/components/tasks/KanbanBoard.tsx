import React, { useEffect, useState } from 'react';
import { useStore } from '../../store/useStore';
import { Task } from '../../types';
import { Box, Card, Button, DragDropContext, Droppable, Draggable, CssBaseline, Stack, TextField, Divider, Chip, ListSubheader } from '@mui/material';
import { makeStyles } from '@mui/styles';
import Swal from 'sweetalert2';
import { v4 as uuidv4 } from 'uuid';

const useStyles = makeStyles({
  kanbanBoard: {
    padding: 2,
    height: 'calc(100vh - 160px)',
  },
  column: {
    borderRadius: 1,
    backgroundColor: (theme: any) => theme.palette.background.paper,
    border: '1px solid #e0e0e0',
    minHeight: 400,
  },
  columnHeader: {
    padding: 1,
    fontWeight: 600,
    fontSize: 14,
  },
  taskCard: {
    padding: 1,
    margin: 0.5,
    backgroundColor: (theme: any) => theme.palette.background.paper,
    borderRadius: 0.5,
    cursor: 'grab',
    transition: 'transform 0.2s',
    '&:hover': {
      transform: 'translateY(-2px)',
    },
  },
  taskTitle: {
    fontSize: 12,
    fontWeight: 500,
    whiteSpace: 'nowrap',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    maxWidth: 200,
  },
  taskMeta: {
    fontSize: 10,
    color: (theme: any) => theme.palette.text.secondary,
    marginTop: 0.25,
  },
  addTaskButton: {
    margin: 0.5,
    width: '100%',
  },
});

interface KanbanColumn {
  id: 'todo' | 'in_progress' | 'review' | 'done';
  title: string;
  tasks: Task[];
}

interface KanbanBoardProps {
  projectId?: string;
}

export const KanbanBoard: React.FC<KanbanBoardProps> = ({ projectId }) => {
  const { user, isAdmin, activeSession, remainingSeconds, totalSeconds, isTimerRunning, selectedTaskId, taskTimers, setActiveSession, setIsTimerRunning, setRemainingSeconds, setSelectedTaskId, toggleTimer, resetCurrentTimer } = useStore();
  const classes = useStyles();
  const [columns, setColumns] = useState<KanbanColumn[]>([
    { id: 'todo', title: 'To Do', tasks: [] },
    { id: 'in_progress', title: 'In Progress', tasks: [] },
    { id: 'review', title: 'Review', tasks: [] },
    { id: 'done', title: 'Done', tasks: [] },
  ]);
  const [draggingTask, setDraggingTask] = useState<Task | null>(null);
  const [draggedTaskId, setDraggedTaskId] = useState<string | null>(null);
  const [overTargetId, setOverTargetId] = useState<string | null>(null);

  // Fetch tasks from API based on projectId
  useEffect(() => {
    fetchTasks();
  }, [projectId]);

  const fetchTasks = async () => {
    try {
      const response = await fetch(`/api/tasks/?project_id=${projectId || ''}`);
      if (!response.ok) throw new Error('Failed to fetch tasks');
      const tasks: Task[] = await response.json();
      
      // Group tasks by status
      const statusMap: Record<string, Task[]> = {
        'todo': [],
        'in_progress': [],
        'paused': [],
        'completed': [],
        'cancelled': [],
      };
      
      tasks.forEach(task => {
        const status = task.status || 'todo';
        if (statusMap[status as keyof typeof statusMap] !== undefined) {
          statusMap[status as keyof typeof statusMap].push(task);
        } else {
          statusMap['todo'].push(task);
        }
      });
      
      setColumns([
        { id: 'todo', title: 'To Do', tasks: statusMap['todo'] },
        { id: 'in_progress', title: 'In Progress', tasks: statusMap['in_progress'] },
        { id: 'review', title: 'Review', tasks: statusMap['paused'] || [] },
        { id: 'done', title: 'Done', tasks: statusMap['completed'] || [] },
      ]);
    } catch (error) {
      console.error('Error fetching tasks:', error);
      Swal.fire('Error', 'Failed to load tasks', 'error');
    }
  };

  // Update task status when moved
  const handleTaskMove = async (taskId: string, newStatus: string) => {
    try {
      const response = await fetch(`/api/tasks/${taskId}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ status: newStatus }),
      });
      if (!response.ok) throw new Error('Failed to update task');
      const updatedTask: Task = await response.json();
      
      // Update local state
      setColumns(prev => prev.map(column => 
        column.id === overTargetId 
          ? { ...column, tasks: column.tasks.map(t => t.id === taskId ? updatedTask : t) }
          : column
      ));
      
      // Refresh tasks to stay in sync
      fetchTasks();
    } catch (error) {
      console.error('Error updating task:', error);
      Swal.fire('Error', 'Failed to update task status', 'error');
    }
  };

  // Render task card
  const renderTask = (task: Task) => {
    const isSelected = selectedTaskId === task.id;
    const timerInfo = taskTimers[task.id];
    const estimatedMinutes = task.estimated_minutes || 25;
    
    return (
      <Draggable
        key={task.id}
        draggableId={task.id.toString()}
        index={columns[task.status || 'todo'].tasks.indexOf(task)}
      >
        {(provided) => (
          <Card
            className={classes.taskCard}
            ref={provided.innerRef}
            style={{
              width: 300,
              boxShadow: '0 2px 4px rgba(0,0,0,0.1)',
              ...isSelected && { border: '2px solid #3f51b5' },
            }}
          >
            <Box sx="pt-2">
              <Box sx="pb-1">
                <Box component="div" sx={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  <span className={classes.taskTitle}>{task.title || 'Untitled Task'}</span>
                </Box>
                {task.description && (
                  <Box component="div" sx={{ fontSize: 10, color: (theme: any) => theme.palette.text.secondary, mb: 1 }}>
                    {task.description.substring(0, 50)}{task.description.length > 50 ? '...' : ''}
                  </Box>
                )}
              </Box>
              <Box sx="pt-1">
                <Box component="div" sx={{ fontSize: 10, color: (theme: any) => theme.palette.text.secondary }}>
                  <Chip label={task.priority || 'medium'} size="small" />
                  <span>{task.estimated_minutes || 25} min</span>
                </Box>
                {timerInfo && (
                  <Box component="div" sx={{ fontSize: 10, color: (theme: any) => theme.palette.text.secondary, mt: 0.25 }}>
                    {timerInfo.remainingSeconds ? `${timerInfo.remainingSeconds / 60}m remaining` : ''}
                  </Box>
                )}
                {isSelected && task.status !== 'completed' && task.status !== 'cancelled' && (
                  <Box component="div" sx={{ p: 1, fontSize: 10, color: (theme: any) => theme.palette.text.secondary }}>
                    <Button
                      variant="text"
                      size="small"
                      onClick={() => {
                        setSelectedTaskId(task.id);
                        setIsTimerRunning(!isTimerRunning);
                        toggleTimer();
                      }}
                    >
                      {isTimerRunning ? 'Pause' : 'Start Timer'}
                    </Button>
                  </Box>
                )}
              </Box>
            </Box>
          </Card>
        )}
      </Draggable>
    );
  };

  // Render column header
  const renderColumnHeader = (column: KanbanColumn) => (
    <Box sx={classes.columnHeader} sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
      <span>{column.title}</span>
      <Button
        variant="text"
        size="small"
        onClick={() => Swal.fire({
          title: 'Add Task',
          input: 'text',
          inputLabel: 'Task title',
          showCancelButton: true,
          confirmButtonText: 'Create',
          cancelButtonText: 'Cancel',
          inputValidator: (value: string) => {
            if (!value) return 'You need to write something!';
          },
        }).then((result) => {
          if (result.isConfirmed && result.value) {
            fetch('/api/tasks/', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
              },
              body: JSON.stringify({
                title: result.value,
                project_id: projectId,
                status: column.id,
              }),
            }).then(async (res) => {
              if (res.ok) {
                await fetchTasks();
                Swal.fire('Created', 'Task created successfully', 'success');
              }
            });
          }
        }))
        }
        >
          + Add Task
        </Button>
      </Box>
    </Box>
  );

  return (
    <Box className={classes.kanbanBoard}>
      <CssBaseline />
      <Stack direction="row" spacing={1} overflowX="auto">
        {columns.map((column) => (
          <Box key={column.id} sx={{ flex: 1, minWidth: 300 }}>
            <Box sx={classes.column}>
              {renderColumnHeader(column)}
              <Divider />
              <Box sx={{ flex: 1, overflowY: 'auto' }}>
                {column.tasks.length === 0 && (
                  <Box sx={{ padding: 2, textAlign: 'center', color: 'text.secondary' }}>
                    No tasks in this column
                  </Box>
                )}
                {column.tasks.map((task) => renderTask(task))}
              </Box>
            </Box>
          </Box>
        ))}
      </Stack>
    </Box>
  );
};