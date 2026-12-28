# Project Evolution Plan: From Focus Timer to Project Management Software

## Overview
This document outlines the strategic evolution of the "Focus Web" application from a productivity timer app into a full-featured project management software. The plan addresses backend, frontend, and infrastructure improvements needed for a professional PM product.

---

## Current State Assessment

### Strengths (Existing PM Foundation)
- **Basic project/task infrastructure** already in place (models, APIs, admin console)
- **Focus/Timer integration** unique differentiator vs. traditional PM tools
- **Idempotency support** for offline/online sync
- **Batch aggregation** avoiding N+1 query problems
- **Soft-delete** pattern for data safety
- **Role-based access** (admin/user differentiation)
- **Audit logging** for compliance

### Gaps for PM Software
- No subtask/dependency hierarchy
- No Kanban/agile board views
- No milestone/roadmap planning
- No time billing/cost tracking
- No collaboration features
- Limited analytics (descriptive only, no predictive)
- No API/webhook integrations
- No search/fuzzy filtering
- Basic UI, not PM-optimized

---

## Evolution Roadmap

### Phase 1: Core PM Enhancements (Sprint 1-2)

#### Backend Changes
1. **Add Task Hierarchy**
   - Add `parent_task_id` foreign key to tasks table
   - Add `depth` field for nesting limits
   - Implement recursive CTE queries for getting task trees
   - Update `TaskCreate`, `TaskUpdate` schemas to support optional parent

2. **Milestone Support**
   - Create `milestones` table or add to projects
   - Add `target_date` and `completion_percentage` fields
   - Link tasks to milestones

3. **Improved Analytics**
   - Add `planned_vs_actual` tracking per project
   - Track estimated vs actual focus minutes
   - Add velocity metrics (tasks completed per sprint)

#### Frontend Changes
1. **Task Detail Enhancement**
   - Show subtask hierarchy
   - Display task dependencies
   - Add dependency visualization

2. **Project View Improvements**
   - Show milestone progress
   - Display estimated vs actual time charts

---

### Phase 2: Agile Board & Collaboration (Sprint 3-4)

#### Backend Changes
1. **Kanban Board API**
   - Endpoint: `GET /kanban-board?project_id=...&status_filter=...`
   - Support WIP limits per column
   - Support swimlanes by assignee/priority

2. **Comment & Attachment System**
   - `comments` table: task_id, user_id, content, created_at
   - `attachments` table: task_id, user_id, filename, s3_key, created_at
   - File upload endpoint with presigned URL generation

3. **Mentions & Notifications**
   - `@username` support in comments
   - Notification preferences per user
   - Webhook endpoints for real-time updates

#### Frontend Changes
1. **Kanban Board Component**
   - Column statuses: To Do, In Progress, Review, Done
   - Drag-and-drop reordering
   - WIP limit indicators
   - Filter by assignee/priority

2. **Comment Thread**
   - threaded comments per task
   - Mention `@` handling
   - File preview for attachments

3. **User Avatars in UI**
   - Show assignees on tasks
   - Hover tooltips with user info

---

### Phase 3: Roadmap & Planning (Sprint 5-6)

#### Backend Changes
1. **Roadmap/Gantt Chart Data**
   - Endpoint: `GET /roadmap?project_id=...`
   - Calculate critical path
   - Support task dependency graphs
   - Milestone timeline visualization

2. **Project Templates**
   - `project_templates` table: name, description, default tasks
   - Create from template endpoint
   - Template sharing capability

3. **Resource Management**
   - Track resource allocation per task
   - Load balancing across projects
   - Capacity planning views

#### Frontend Changes
1. **Roadmap View**
   - Interactive Gantt chart
   - Dependency visualization (arrows between tasks)
   - Milestone markers
   - Critical path highlighting

2. **Template Manager**
   - Create/save project templates
   - Apply templates to new projects
   - Template library browsing

---

### Phase 4: Advanced Features & Integrations (Sprint 7-8)

#### Backend Changes
1. **Time Billing & Cost Tracking**
   - Billable rate per user/project
   - Export invoicing data
   - Cost vs budget tracking

2. **API & Webhooks**
   - REST API v2 with OpenAPI spec
   - Webhook subscriptions per user/project
   - Rate limiting per API key
   - OAuth2 integration support

3. **Search & Fuzzy Filtering**
   - Full-text search across titles/descriptions
   - Fuzzy matching
   - Saved searches / filters

4. **Integration SDK**
   - Webhook event types definition
   - Zapier/Make.com compatible endpoints
   - Webhook retry logic

#### Frontend Changes
1. **Advanced Search**
   - Global search bar
   - Filter chips (project, assignee, status)
   - Saved search presets

2. **Integration Settings**
   - Webhook configuration UI
   - API key management
   - Connection health status

---

### Phase 5: UI/UX & Polish (Sprint 9-10)

#### Visual Design
1. **PM-Optimized UI**
   - Kanban board styling (card-based, not table-based)
   - Gantt chart library integration (e.g., Chart.js, D3)
   - Color-coded priority/tags system
   - Bulk action toolbar

2. **Responsive Design**
   - Mobile-friendly Kanban
   - Collapsible sidebars for narrow screens
   - Touch-friendly timers

3. **Accessibility**
   - ARIA labels across all PM components
   - Keyboard navigation for boards
   - Color contrast improvements

---

## Technical Debt & Refactoring

### Backend Refactoring
1. **Pagination Improvements**
   - Cursor-based pagination for large datasets
   - Consistent `updated_after`/`created_after` delta sync patterns

2. **Error Handling Standardization**
   - Custom exception handlers
   - Error response format consistency
   - Validation error details formatting

3. **OpenAPI Documentation**
   - Auto-generated docs improvements
   - Example responses for all endpoints
   - Security scheme documentation

### Frontend Refactoring
1. **State Management**
   - Extract PM-specific state slices
   - Middleware for optimistic updates
   - Query state management (React Query or SWR consideration)

2. **Component Library**
   - Extract reusable PM components
   - Kanban card, Gantt chart, milestone progress
   - Consistent form patterns

3. **Type Safety**
   - Comprehensive TypeScript types for all API responses
   - Shared types between frontend/backend
   - Runtime type validation (zod/yup)

---

## Migration Strategy

### Data Migration
1. **Backward Compatibility**
   - Keep existing tables, add new columns with defaults
   - Migration scripts for existing projects/tasks
   - Soft ensure no data loss during upgrades

2. **Feature Flags**
   - Toggle new PM features on/off per user
   - Gradual rollout via config
   - A/B testing capability

### Deployment
1. **Environment Configuration**
   - New env vars for PM features
   - Feature flag defaults
   - Database migration scripts

2. **CI/CD Updates**
   - Database migration steps
   - Frontend build optimization
   - Feature flag testing

---

## Success Metrics

### KPIs for PM Software Evolution
1. **Adoption Rate**: % of users creating projects vs. just using timer
2. **Task Completion Rate**: Tasks completed per active user
3. **Feature Usage**: Kanban board usage, milestone tracking, collaboration features
4. **Time Tracking Accuracy**: Estimated vs actual minutes variance
5. **User Satisfaction**: NPS score for PM features
6. **Retention**: Return rate after 30 days with PM features enabled

### Technical Metrics
- API response times < 200ms for list operations
- Database query optimization (no N+1 queries)
- 95%+ test coverage on new PM endpoints
- 99.9% uptime for admin/API endpoints

---

## Implementation Priority Matrix

| Feature | Impact | Effort | Priority |
|---------|--------|--------|----------|
| Task hierarchy (parent/child) | High | Medium | P1 |
| Kanban board view | High | High | P1 |
| Milestones & roadmap | High | High | P2 |
| Comments & mentions | Medium | Medium | P2 |
| Time billing/cost tracking | Medium | Medium | P3 |
| Search & filtering | Medium | Low | P2 |
| Project templates | Low | Medium | P3 |
| API/webhooks | High | High | P2 |
| Gantt chart visualization | Medium | High | P3 |
| Resource allocation | Low | High | P3 |
| Integration SDK | Low | High | P3 |

**P1 = Must have for v1.0 PM software**
**P2 = Should have for v1.1**
**P3 = Nice to have for v1.2+**

---

## Immediate Action Items (Next 48 Hours)

1. **Audit existing code** for PM feature gaps (completed ✓)
2. **Add parent_task_id field** to Task model and API
3. **Create Kanban board prototype** in frontend
4. **Update API schemas** for new fields
5. **Write tests** for new PM endpoints
6. **Update documentation** with PM roadmap
7. **Set up feature flag** config for gradual rollout
8. **Plan database migration** strategy

---
*Plan generated for evolving Focus Web from productivity timer to project management software.*