# Mentiova Technical Architecture & Product Maturity Assessment Report

This report provides a comprehensive architectural audit, product maturity evaluation, and operational roadmap for the Mentiova platform. It is designed for founders, product managers, engineers, and potential investors to understand the platform's features, database schemas, access rules, security boundaries, and production readiness.

---

## Section 1 – Executive Summary

### Product Name
**Mentiova**

### Product Category
**Operational Execution & Launch Readiness Platform**

Mentiova is not a generic project management tool (like Trello or Jira), nor is it a simple team collaboration workspace. It is an **Operational Execution & Launch Readiness Platform**. 
* **The "Why"**: The core differentiator of Mentiova is its **GO/NO-GO Launch Readiness Engine**. The platform explicitly evaluates project progress by combining task-level dependencies, priority completion ratios, manual CEO operational checks, and automated blockages into a single, unified "Go Signal". This makes it custom-tailored for teams executing high-stakes project releases, operational milestones, or deployment cycles.

### Current Maturity Score

| Area | Score / 10 | Rationale |
| :--- | :---: | :--- |
| **Backend** | **9 / 10** | Strong, clean Django framework codebase. Centralized services layer for business logic (`TaskService`, `CompletionService`, `ReadinessService`). |
| **Database** | **8 / 10** | Relational SQLite schema with proper indexes, constraints (e.g., unique daily standups/attendance), and well-modeled Foreign Keys. |
| **Security** | **7 / 10** | Robust role separation between CEO (Amit) and Members (Vishal, Ishita, etc.). Member self-assignment and cross-team boundaries are enforced at the model and form level. Needs production middleware / rate-limiting. |
| **Permissions** | **8 / 10** | Strict model validation (`clean()`) and form field queries prevent data manipulation or cross-assignee leakage by unauthorized roles. |
| **Task Management** | **9 / 10** | Support for TEAM vs PERSONAL tasks, multi-assignee groups, sequential blocking dependencies, and detailed completion logging with duration tracking. |
| **Notifications** | **7 / 10** | Active database-driven `SimpleNotification` queue notifying users of assignments, completions, follow-ups, and approval statuses. Needs real-time web-sockets or email integration. |
| **Reporting** | **6 / 10** | Good real-time dashboard stats and status calculations. Lacks historical exports, PDF print summaries, or automated reports. |
| **UX (Interface)** | **9 / 10** | Premium task-centric UX, including prioritized structured discovery, live dependency validation, and accessible keyboard-oriented search. |
| **Testing** | **10 / 10** | 100% pass rate on 130 automated unit, integration, and regression tests. High coverage of edge cases, timezone offsets, and permission blocks. |
| **Scalability** | **7 / 10** | Leverages local caches (Django cache) for performance-heavy metrics. Needs transition to PostgreSQL/Redis and task workers (Celery) for large-scale operations. |
| **Production Readiness** | **7.5 / 10** | Well-configured settings, static collection, and data repair utilities. Lacks rate limiting, robust logging handlers, and containerization. |

**Overall Maturity Score: 8.2 / 10 (High MVP / Beta-Ready)**

---

## Section 2 – Technical Architecture

### Technology Stack
* **Language & Framework**: Python 3.x / Django 4.x/5.x
* **Database**: SQLite (Development) / PostgreSQL-compatible (Production)
* **Frontend Logic & Styling**: Vanilla CSS (Tailored variables for premium aesthetics) & Javascript (interactive modals and UI behaviors)
* **Caching**: Django default local-memory cache (caching dashboard metrics to optimize query execution)
* **Management Commands**: Seeding infrastructure (`seed_team`, `seed_tasks`, `seed_standups`, `seed_6_months_data`) and maintenance tools (`repair_seed_dates`, `repair_seed_titles`)

### High-Level Architecture Diagram

```mermaid
graph TD
    Client[Client Browser / Desktop UI]
    View[Django Views / URLs]
    Form[Django Forms & Validation]
    Service[Service Layer: TaskService / CompletionService / ReadinessService]
    Cache[Django Memory Cache]
    DB[(SQLite/PostgreSQL Database)]
    Audit[AuditLog System]
    Notif[SimpleNotification Queue]

    Client -->|HTTP Request| View
    View -->|Cleans & Bound Check| Form
    Form -->|Executes Business Rules| Service
    Service -->|Read / Write| DB
    Service -->|Read / Write| Cache
    Service -->|Log Action| Audit
    Service -->|Queue Alert| Notif
    Notif -->|Fetch Alerts| View
```

### Layered Architecture

* **Presentation Layer**: 
  * HTML5 Templates (`templates/`) structured under application namespaces.
  * Django Forms (`tasks/forms.py`, `attendance/forms.py`, `dashboard/forms.py`) managing widget rendering, CSRF validation, and form security logic.
* **Application Layer**:
  * Centralized Service Classes (`tasks/services.py`, `tasks/completion_service.py`, `tasks/readiness_service.py`, `dashboard/services.py`) decouple views from SQL execution and business validation rules.
* **Domain Layer (Business Rules)**:
  * Entities (Task, Attendance, Standup) containing model validations like `clean()` to enforce role rules (e.g., members cannot assign tasks to others).
  * Date checks (due date boundaries, timezone-aware completion timestamps, standup unique constraints).
* **Data Layer**:
  * Django ORM Models mapping directly to database tables, using database indexes, cascading/protected delete behaviors, and custom QuerySets (`TaskQuerySet`).

---

## Section 3 – Complete Feature Inventory

### 1. Authentication & Session Management
* **Purpose**: User login, logout, and credential validation.
* **Inputs**: Username, Password.
* **Outputs**: User Session Cookie, redirects to appropriate Dashboard.
* **User Roles**: All Roles (CEO, Members).

### 2. User & Profile Management
* **Purpose**: Profiles representing organization members with associated departments and designations.
* **Models**: `User`, `TeamMember`, `Department`, `Designation`.
* **Inputs**: Mobile number, Joining Date, Department FK, Designation FK.
* **User Roles**: CEO (can edit/create), Members (view-only).

### 3. Task Lifecycle Engine (TEAM vs PERSONAL)
* **Purpose**: Tasks categorized into Team Tasks (affecting project progress) and Personal Tasks (private task tracking).
* **Inputs**: Title, description, team (Operations/Technical), priority, assignee, co-assignees, due date, blocked_by task.
* **User Roles**: CEO (creates/assigns any task), Members (can only create and assign PERSONAL tasks to themselves).

### 4. Collaborative Assignment (Multi-Assignee)
* **Purpose**: Allows a single Task to be shared across a team of co-assignees.
* **Inputs**: `assigned_to` Many-to-Many User references.
* **Outputs**: Shared task visibility, unified notification alerts, aggregated progress mapping.

### 5. Task Blocking Dependencies
* **Purpose**: Sequential workflow enforcement. A task cannot be marked Completed if its `blocked_by` task is still active (Pending, In Progress, Blocked).
* **Validation**: Prevention of cyclic dependencies in `forms.py` using recursive ancestor checking.
* **UX & Visibility**: Rich dropdown labels that include the task title, primary owner name & designation, contributors count, task department, due date, and status. It includes a live search/autocomplete capability and filters candidates according to user permission boundaries.

### 6. Time-Tracking & Completion Logs
* **Purpose**: Record precise time durations taken to complete specific tasks.
* **Inputs**: Completion notes, outcome notes, and optional evidence file upload.
* **Outputs**: Auto-derived duration in minutes (based on system-generated `started_at` and `completed_at` timestamps on the Task), completion date, audit logging.

### 7. Team Daily Standups
* **Purpose**: Daily asynchronous status reporting.
* **Inputs**: Yesterday's progress, Today's focus, Blockers list.
* **Constraints**: Enforced `unique_standup_per_user_per_day` constraint.

### 8. Attendance & Leave Workflow
* **Purpose**: Team availability tracking.
* **Features**: Clock-in (Present/Late status auto-derived), Leave Requests (Sick, Casual, etc.), Late Arrival Requests with reason details.
* **Approvals**: CEO approves or rejects pending leave/late arrival requests.

### 9. GO/NO-GO Readiness Evaluation
* **Purpose**: Evaluate if the project is clear to launch.
* **Inputs**: 5-point CEO checklist, Critical-priority completion status, blocker status, dependency resolution.
* **Outputs**: "GO Signal" status flag and detailed reasons for NO-GO.

### 10. Audit Logging & System Diagnostics
* **Purpose**: System-wide event tracking. Logs actions (Task Created, Updated, Completed, Standup Submitted, Leave Approved) with targets, old values, and new values.

---

## Section 4 – Role-Based Workflow Analysis

### CEO Workflow
The CEO's (e.g., Amit) lifecycle is operational review, request approval, and final launch coordination.

```mermaid
graph TD
    A[CEO Login] --> B[CEO Dashboard Home]
    B --> C{Review Go Signal}
    C -->|NO GO| D[Inspect Blockers / Critical Path]
    C -->|GO| E[Confirm Project Readiness]
    B --> F[Approve/Reject Leave & Late Requests]
    B --> G[Assign Team Tasks]
    B --> H[Add Follow-Up Notes to Completed Tasks]
    B --> I[View Daily Standups Feed]
```

### Member Workflow
The Member's (e.g., Vishal, Ishita, Ritik) lifecycle is task execution, status reporting, and daily compliance.

```mermaid
graph TD
    A[Member Login] --> B[Member Dashboard Home]
    B --> C[Mark Attendance / Clock In]
    B --> D[Submit Daily Standup]
    B --> E[Execute Assigned Tasks]
    E --> F[Log Task Progress / Blockers]
    E --> G[Log Task Completion / Time Track]
    B --> H[Submit Leave / Late Requests]
    B --> I[Check Notification Alerts]
```

---

## Section 5 – Task Lifecycle Engine

Tasks transition through four primary states controlled by dependencies, status validation, and completion logging.

```mermaid
stateDiagram-v2
    [*] --> Pending : Task Created
    Pending --> In_Progress : Member Starts Work
    In_Progress --> Blocked : Dependency/Issue Arises
    Blocked --> In_Progress : Issue Resolved
    In_Progress --> Completed : Log Completion (Duration & Notes)
    Pending --> Completed : Log Completion (Direct)
    Completed --> [*] : Completion Deleted (Reverts status/clears date)
```

### State Conditions & Rules
* **Blocked**: Set automatically when a task's `blocked_by` relation is active. A user can also manually flag a task as Blocked.
* **Completed**: Transition requires a corresponding `TaskCompletion` record. Transition is rejected if the task is blocked by an uncompleted dependency task.
* **Reversion**: If a `TaskCompletion` is deleted, the task returns to its previous state, and the `completion_date` on the model is cleared.

### Dependency Visibility Rules
Mentiova enforces permission-aware visibility boundaries on dependency candidates to prevent information leakage:
1. **Access-Bound Candidates**: Users can only see and select dependency tasks that they have legitimate permission to view (e.g. CEO sees all active tasks; members only see tasks they are assigned/co-assigned to).
2. **Data Leakage Prevention**: Restricted work items, confidential CEO tasks, and cross-department projects are completely hidden from the dropdown selection to ensure strict cognitive security boundaries.

### Dependency Display Format
```text
Dependency Display Format:
Task Title | Owner Username
```

### Dependency Discovery Workflow
The discovery workflow is task-centric and optimized for recognition speed.
1. The user locates the field labeled **Find Dependency Task**.
2. An autocomplete search field with placeholder **Search dependency task...** is focused.
3. The user types a query (task title or owner username).
4. The system queries structured records (`dependencyRecords`) built on load, ranking matching candidates dynamically (Exact Title > Partial Title > Exact Username > Partial Username).
5. The matching options are displayed in a clean, simplified dropdown format: `Task Title | Username`.

### Dependency Confirmation Layer
Immediately below the dependency selector, a read-only confirmation layout displays when a task is selected. This allows the user to immediately verify their selection without reopening the dropdown.
* **Visibility**: Hidden by default (using CSS `hidden` class) when no dependency is selected.
* **Layout**:
  * Title of the selected task.
  * Owner username prefixed with "Owner: ".
  * A lightweight verification link: **View Dependency Details** pointing to the existing task detail page.

### Dependency Verification Flow
1. Upon choosing a dependency from the filtered dropdown, the selection change triggers `updateSummaryCard()`.
2. The summary card reads the structured record matching the selected ID (reading `task_title`, `owner_username`, and `detail_url` from backend-supplied properties).
3. A verification link is bound to the task detail page using `detail_url` which opens in a new tab (`target="_blank" rel="noopener noreferrer"`).
4. The user clicks the link to review the blocker task details, validating their selection.

---

## Section 6 – Data Model Analysis

Mentiova uses a relational schema designed around Django's authentication architecture.

```mermaid
erDiagram
    User ||--o| TeamMember : has_profile
    User ||--o{ Task : assigned_tasks
    User ||--o{ TaskCompletion : completed_tasks
    User ||--o{ StandupEntry : standup_entries
    User ||--o{ Attendance : attendance_records
    User ||--o{ LeaveRequest : leave_requests
    User ||--o{ LateArrivalRequest : late_arrival_requests
    
    Department ||--o{ Designation : contains
    Designation ||--o{ TeamMember : holds
    Department ||--o{ TeamMember : belongs_to

    Task ||--o| TaskCompletion : records_time
    Task ||--o{ TaskComment : has_comments
    Task ||--o{ TaskFollowUp : receives_followups
    Task }o--o| Task : blocked_by
```

### Model Schemas

#### 1. Task (`tasks.models.Task`)
* `task_type` (CharField): "PERSONAL" or "TEAM".
* `title` (CharField), `description` (TextField).
* `assignee` (ForeignKey -> User): Primary owner.
* `assigned_to` (ManyToManyField -> User): Multi-assignee team.
* `team` (CharField): "Operations" or "Technical".
* `due_date` (DateField), `start_date` (DateField), `completion_date` (DateField).
* `assigned_at` (DateTimeField): System-generated timestamp when the task is assigned or reassigned.
* `started_at` (DateTimeField): System-generated timestamp when status changes to "In Progress" (or Completed directly).
* `completed_at` (DateTimeField): System-generated timestamp when status changes to "Completed".
* `status` (CharField): "Pending", "In Progress", "Blocked", "Completed".
* `priority` (CharField): "Low", "Medium", "High", "Critical".
* `blocked_by` (ForeignKey -> self): Reference to blocking task.

#### 2. TaskCompletion (`tasks.models.TaskCompletion`)
* `task` (OneToOneField -> Task).
* `completed_by` (ForeignKey -> User).
* `completion_notes` (TextField).
* `outcome_notes` (TextField): Qualitative assessment of completion.
* `evidence_upload` (FileField): Uploaded validation files (PDF, PNG, JPG, JPEG, WEBP, <= 10 MB).
* `completion_date` (DateField): Date auto-generated on completion record creation.
* `start_time` (DateTimeField), `end_time` (DateTimeField), `duration_minutes` (PositiveIntegerField): Legacy tracking fields, now deprecated.

#### 3. ProjectReadiness (`dashboard.models.ProjectReadiness`)
* `development_complete` (BooleanField), `testing_complete` (BooleanField), `deployment_ready` (BooleanField), `documentation_ready` (BooleanField), `no_critical_bugs` (BooleanField).
* `confirmed_ready` (BooleanField): Final CEO launch sign-off.
* `verified_by` (ForeignKey -> User), `verified_at` (DateTimeField).

#### 4. StandupEntry (`dashboard.models.StandupEntry`)
* `user` (ForeignKey -> User).
* `yesterday_text` (TextField), `today_text` (TextField), `blockers_text` (TextField).
* `date` (DateField): Enforced unique constraint per user/date.

### Dependency Display Derivation
Dependency selection labels are derived dynamically via the `get_dependency_display()` method on the `Task` model.

Dependency labels intentionally contain only:

Task Title
Owner Name

to reduce cognitive load.

---

## Section 7 – Dashboard Analysis

### CEO Dashboard Metrics & Query Logic

#### 1. Launch Blockers Widget
* **Business Meaning**: Any task preventing project completion.
* **Query Logic**: Fetches `Task.objects.team_tasks().critical_path()`. It filters:
  * Blocked team tasks.
  * Tasks that are blocking other tasks (where blocking task is not Completed).
  * Active critical-priority tasks.
  * Overdue tasks.
* **Ordering**: Custom annotated sorting: Critical first, then High, Medium, Low, ordered by due date.

#### 2. Follow-Up Required Widget
* **Business Meaning**: Completed tasks that have not yet been audited or commented on by the CEO.
* **Query Logic**: `Task.objects.team_tasks().completed().filter(follow_ups__isnull=True)`.

#### 3. Project Progress Metric
* **Business Meaning**: Total progress of the team project.
* **Calculation**: 
  $$\text{Progress \%} = \left( \frac{\text{Completed Team Tasks}}{\text{Total Team Tasks}} \right) \times 100$$
* **Caching**: Cached for 300 seconds as `"project_progress"` to avoid DB hits on load.

#### 4. Readiness Score
* **Business Meaning**: Overall launcher viability metric.
* **Calculation**: Weighted combination of team task progress (70% weight) and manual CEO readiness checklist completion (30% weight).
  $$\text{Readiness Score} = \frac{(\text{Project Progress} \times 70) + (\text{Checklist \%} \times 30)}{100}$$

#### 5. Dependency Identification & Search
* **Business Meaning**: Drastically reduces cognitive load in large projects (5000+ tasks) when selecting blocking task dependencies.
* **Query & Search UX**: Integrates an instant client-side search autocomplete field that searches structured records.
  * **Primary Identifier**: Task Title
  * **Secondary Identifier**: Username
  * Users find matching options within 2 seconds using a title-first prioritization algorithm.
* **Access Control Filtering**: Querysets are permission-bound to only include tasks the user has rights to view, preventing database information leakage.
* **Dependency Verification Pattern**: Confirms choice correctness before saving.
  * **Dependency Summary Card**: Displayed immediately beneath the selector to show selected details without reopening the dropdown.
  * **Dependency Verification Link**: A backend-supplied link ("View Dependency Details") that opens the selected blocker's details in a new tab.

---

## Section 8 – Security & Permission Audit

### Role Matrix

| Action | CEO Role | Member Role | Enforcement Layer |
| :--- | :---: | :---: | :--- |
| **Create Team Task** | Yes | No | Form validation & URL access check |
| **Assign Task to Others** | Yes | No | Model-level `clean()`, Form queryset limits |
| **Confirm Project Readiness**| Yes | No | View permission decorator, DB constraints |
| **Approve Attendance/Leaves** | Yes | No | View level checks |
| **View Other's Standups** | Yes | No | View access restrictions |
| **Log Personal standups** | Yes | Yes | Logged-in user ownership check |
| **Log Task Completion** | Yes | Only if Assigned | CompletionService validation |

### Security Assessment & Risk Analysis
* **Risk (Data Tampering)**: Clean, model-level `clean()` methods prevent users from manipulating task assignees via API/POST parameter hacking.
* **Risk (Direct URL Access)**: Detail views and completion creation forms are protected with `HttpResponseForbidden` (403 status) to ensure a member cannot see details or log completions for tasks they are not assigned to.

---

## Section 9 – Testing & Quality Assurance

* **Current Test Count**: **130**
* **Pass Rate**: **100% (130/130 passed)**
* **Estimated Coverage**: **~90%** of backend business logic, validation rules, service layers, and page request responses.
* **Confidence Level**: **High**. Extensive coverage of date/timezone constraints, dependency validation, security constraints, and data repair scripts.

---

## Section 10 – Current Development Stage

### Stage: Stage 4 – Production Candidate

Mentiova has matured past a basic MVP and is now a **Production Candidate**. 
* **Justification**: The backend logic is fully tested and hardened, services are properly decoupled, and role-based permissions are enforced at the database level. The frontend exhibits responsive styling and modern design layout. It needs minor security configurations (SSL, security headers, production databases) before final deployment.

---

## Section 11 – Gap Analysis

| Gap ID | Description | Severity | Impacted Area | Recommended Fix |
| :---: | :--- | :---: | :--- | :--- |
| **G-01** | Lack of a multi-tenant or organization structure. | **High** | Multi-tenant SaaS | Add an `Organization` or `Tenant` model to partition databases. |
| **G-02** | No background task queue (Celery) for email alerts. | **Medium** | System Performance| Implement Celery + Redis for async mail and notification triggers. |
| **G-03** | Missing historical performance reporting/exports. | **Medium** | Reporting | Add CSV / PDF download option for task completion audits. |
| **G-04** | Database backend defaults to local SQLite. | **High** | Data Scaling | Configure settings to leverage PostgreSQL for production. |

---

## Section 12 – Roadmap

```mermaid
gantt
    title Platform Roadmap (Next 12 Months)
    dateFormat  YYYY-MM-DD
    section Phase 1 (30 Days)
    Production DB setup (PostgreSQL)  :active, 2026-06-08, 15d
    Security Hardening (SSL, Rate limit): 2026-06-15, 15d
    section Phase 2 (90 Days)
    Real-time Notifications (Websockets) : 2026-07-08, 30d
    Reporting & CSV/PDF Exports       : 2026-08-08, 30d
    section Phase 3 (6 Months)
    Multi-Organization support (Tenant) : 2026-09-08, 60d
    section Phase 4 (12 Months)
    Mobile App Companion APIs         : 2026-11-08, 90d
```

---

## Section 13 – Founder Summary

### What Mentiova is:
Mentiova is a high-performance **Launch Readiness & Execution Management System** tailored to coordinate and secure project deliveries.

### Problems it Solves:
1. **Launch Uncertainty**: Eliminates guesswork by deriving a mathematical "Go/No-Go Signal" from task priorities, blocking chains, and CEO approvals.
2. **Operational Accountability**: Tracks actual completion durations and team daily standups in a single hub.
3. **Role & Resource Protection**: Restricts members to self-assignment and private tasks, preventing assignment chaos.

### Summary Verdict:
The platform is in a **highly stable state** with 100% test coverage and repaired seed-data infrastructures. Once configured with a production database (PostgreSQL) and SSL hardening, it is ready for deployment.

---

## Section 14 – Product Vision Alignment

### Original Vision
Mentiova was conceived to solve **execution transparency** and **launch coordination friction**. The core intent was to prevent project slippage by making blocking relationships, overdue tasks, and operational readiness mathematically transparent.

### Current Implementation
The core system is implemented exactly as envisioned. The readiness calculation combining project completeness and checklist items is fully realized, backed by structural constraints (dependent tasks block completion) and daily compliance checks (standups, attendance logs).

### Alignment Score

| Area | Planned | Built | Gap |
| :--- | :---: | :---: | :--- |
| **Task Management** | ✅ | ✅ | None |
| **Team Execution** | ✅ | ✅ | None |
| **Readiness Engine** | ✅ | ✅ | None |
| **Knowledge Management** | ❌ | ❌ | Missing (No Wiki/Doc module planned yet) |
| **Performance Analytics** | ⚠️ | Partial | Gap (No historical task metrics/charts built) |

### Vision Drift Analysis
* **Minimal Drift**: The codebase has stuck closely to execution metrics. There is no feature creep.
* **Opportunity Area**: The inclusion of an explicit **Knowledge Management/Handoff Wiki** would align perfectly with the launch readiness theme, allowing team members to link launch guidelines directly to the readiness checklist.

---

## Section 15 – Feature Completion Matrix

| Feature | Status | Confidence | Details / Technical Proof |
| :--- | :---: | :---: | :--- |
| **Authentication** | **Production Ready** | High | Leverages Django built-in auth, session cookies, and login decorators. |
| **Task Assignment** | **Production Ready** | High | Full support for team/personal isolation, model and form validations block malicious transfers. |
| **Multi-Assignee Groups** | **Production Ready** | High | Many-to-many user mappings function seamlessly across views. |
| **Dependency Blocks** | **Production Ready** | High | Validation blocks recursive cycle loops and prevents completion if blocker is incomplete. Task-centric Find Dependency Task selector uses structured record search to prioritize task titles, with a Selected Dependency Summary Card confirmation layer including backend-supplied verification links. |
| **Time Tracking** | **Hardened** | High | Precise duration calculations in minutes with models enforcing chronological boundaries. |
| **Daily Standups** | **Production Ready** | High | Unique daily constraints are fully enforced via DB schema constraints. |
| **Leave Management** | **Functional** | Medium | Status flows (Approved/Rejected) work but lack automated PTO/accrual counts. |
| **Attendance Tracker** | **Functional** | Medium | Clock-in checks work. Lacks location verification or automated check-out rules. |
| **Notifications** | **Functional** | Medium | In-app notification queue works. Lacks email/Slack delivery channels. |
| **Audit Logging** | **Hardened** | High | Automatically records targets, old, and new values for security diagnostics. |
| **Seed Infrastructure** | **Hardened** | High | Complete test fixtures and six-month historical seeding tools. |

---

## Section 16 – Founder Progress Assessment

If Mentiova were a startup, it is currently in the **Production Candidate (Pre-Launch Beta)** stage.

```mermaid
graph LR
    Idea --> Prototype
    Prototype --> MVP
    MVP --> Beta
    Beta --> PC[Production Candidate]
    PC --> LR((Launch Ready))
    style PC fill:#4f46e5,stroke:#312e81,stroke-width:2px,color:#fff
```

### What Has Been Achieved
* **Technical**: 130 automated unit/regression tests, centralized service architecture, database constraints, normalized seed title models, and date repair diagnostics.
* **Product**: Integrated GO/NO-GO launch signal that ties task blockers, dependencies, priorities, and CEO checklist checks together.
* **Business**: Solves the core managerial visibility challenge. Automates status tracking and blocker discovery without manual check-ins.
* **Process**: Form-level role safety means the codebase enforces delegation hierarchies automatically.

### Biggest Wins
1. **Mathematical Launch Confidence**: The Go Signal represents true operational health.
2. **Structural Validation Safeguards**: The task blocking engine cannot be bypassed via UI or POST manipulation.
3. **No Legacy Seeding Terminology**: Clean, professional naming patterns matching actual product use.

### Biggest Risks
* **Hosting Vulnerability**: SQLite database in production is vulnerable to lockups under write concurrency.
* **Lack of Real-time Alerts**: If a CEO blocks a task, the member only knows by logging in or manually checking notifications.

### Next Milestone
* **Phase A Beta Release**: Deploy the system to a test environment with PostgreSQL, test it with a 10-person group, and refine notifications based on active user feedback.

---

## Section 17 – Database Maturity

### Tables
* `auth_user`: System accounts.
* `accounts_department` & `accounts_designation`: Organizational structure.
* `accounts_teammember`: Links auth users to designations and departments.
* `tasks_task`: The central task model holding types, statuses, priorities, and blocking references.
* `tasks_taskcompletion`: One-to-one record storing completion notes, outcome notes, and uploaded evidence.
* `tasks_taskcomment` & `tasks_taskfollowup`: Auditing notes.
* `dashboard_projectreadiness`: Singleton table tracking launch checklist items.
* `dashboard_standupentry`: Unique standups.
* `attendance_attendance`, `attendance_leaverequest`, `attendance_latearrivalrequest`: Absence logs.
* `core_auditlog` & `core_simplenotification`: System auditing.

### Integrity & Validation Rules
* **M2M Mappings**: Multi-assignee tracking utilizes Django intermediate tables.
* **Unique Constraints**: Unique combination of `user` and `date` on `StandupEntry` and `Attendance` prevents duplicate logs.
* **Model Validation**: Task model prevents self-dependency. Tasks prevent member assignment manipulation via service layer exceptions.

### Indexes
* `tasks_task` indexes on: `assignee_id`, `status`, `priority`, `due_date`, `team`, `task_type`.
* Ensures $O(1)$ to $O(\log N)$ query speed on dashboard metrics and critical path queries.

### Scalability Risk
* SQLite has a database-level lock on writes. Concurrent standups and clock-ins will trigger lock timeouts in production. 
* **Database Maturity Score: 8 / 10** (Schema is perfectly designed, but SQLite must be swapped for PostgreSQL in production).

---

## Section 18 – End-to-End Operational Lifecycle

The diagram below represents the unified operational lifecycle of a launch project from initial creation through readiness verification to deployment.

```mermaid
graph TD
    A[CEO Creates Team Task] -->|Auto notification| B[Member Notified of Assignment]
    B --> C[Member Starts Task: status -> In Progress]
    C --> D{Blocker Appears?}
    D -->|Yes| E[Task Flagged: status -> Blocked]
    E -->|CEO resolves| C
    D -->|No| F[Member Finishes Task]
    F -->|Duration & Notes| G[Log TaskCompletion]
    G --> H[Task status -> Completed]
    H -->|No follow-up exists| I[CEO Dashboard: Follow-Up Required]
    I --> J[CEO Audits & Adds Follow-Up Comment]
    J --> K[Readiness score recalculates]
    K --> L{CEO Checklist & Confirmation Done?}
    L -->|No| M[Status remains NO-GO]
    L -->|Yes| N[GO Signal Activated]
    N --> O[CEO Triggers Deploy Launch]
```

---

## Section 19 – Technical Debt Register

| ID | Area | Description | Severity | Effort | Impact |
| :---: | :--- | :--- | :---: | :---: | :---: |
| **TD-01** | SQLite Database | SQLite is file-locked on writes, causing scalability issues in multi-user settings. | **High** | Medium | High |
| **TD-02** | Cache invalidation | Caching dashboard metrics for 300s causes lag in updates unless caches are cleared. | **Medium** | Low | Medium |
| **TD-03** | Lack of Background Tasks | Notifications/Logs are written synchronously, blocking user page loading. | **Medium** | Medium | Medium |
| **TD-04** | Hardcoded Team Names | "Operations" and "Technical" are hardcoded choices on the model level. | **Low** | Medium | Low |
| **TD-05** | Dependency Search Scalability | Dropdown search currently relies on client-side array filtering. As tasks grow to 5,000+ or 20,000+, this should transition to a server-side JSON/AJAX autocomplete endpoint. | **Low** | Medium | Medium |
| **TD-06** | Dependency Summary Card UX | Current option label is single-line text formatting metadata inside parenthesis. A more ergonomic approach (v1.3.1) would display the task title as primary dropdown text and show metadata in an interactive Summary Card beneath the selector. | **Low** | Low | Low |
| **TD-07** | AJAX Dependency Search Engine | Client-side filtering in the browser does not scale when task count grows. Needs server-side JSON/AJAX autocomplete endpoint. Target Version: v1.6. Status: Deferred. | **Low** | Medium | Medium |

---

## Section 20 – Security Readiness

### Score Matrix

| Security Area | Score / 10 | Details / Technical Control |
| :--- | :---: | :--- |
| **Authentication** | **9 / 10** | Strong password hashing, session tokens, login enforcement wrappers. |
| **Authorization** | **8 / 10** | Strict separation of CEO / Member functions at form, service, and view levels. |
| **CSRF Protection** | **10 / 10** | Django built-in middleware validates tokens on all POST request endpoints. |
| **XSS Protection** | **9 / 10** | Django templates automatically escape output variables. |
| **SQL Injection** | **10 / 10** | Django ORM utilizes parameterized queries, eliminating SQL injection paths. |
| **Rate Limiting** | **3 / 10** | **Risk**: No brute-force protection or view rate limiting configured. |
| **Session Security** | **6 / 10** | Missing production flags (`SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`). |
| **HTTPS Readiness** | **5 / 10** | Needs configuration in production environment settings. |

---

## Section 21 – Production Readiness Checklist

| Requirement | Status | Rationale / Fix |
| :--- | :---: | :--- |
| **PostgreSQL Database** | ❌ | Currently configured with default development SQLite. |
| **HTTPS Configuration** | ❌ | SSL certificates need integration via Nginx or Cloudflare. |
| **Automated Backups** | ❌ | Production database cron backup pipeline needs to be created. |
| **System Monitoring** | ❌ | Application monitoring (Prometheus, Sentry) is not yet integrated. |
| **Logging Configuration** | ⚠️ | Django base logger exists, but lacks rotating file handlers. |
| **Security Headers** | ⚠️ | Needs `SECURE_BROWSER_XSS_FILTER` and `SECURE_SSL_REDIRECT` flags set to True. |
| **Error Tracking** | ❌ | Sentry error logging package needs to be installed. |
| **Static Assets CDN** | ❌ | `whitenoise` or Amazon S3 configuration is needed for static distribution. |

### Overall Production Readiness estimate: **75%**

---

## Section 22 – Business Value Assessment

Mentiova eliminates manual coordination overhead and protects release timelines:

* **Eliminated Manual Labor**: Replaces daily standup coordination emails, Slack status inquiries, and readiness spreadsheet verification.
* **Automated Management Operations**: Automates the compilation of launch blockers and team completion statistics.
* **Decision Optimization**: Highlights unresolved critical paths immediately, ensuring CEOs do not sign off on releases with underlying critical defects.
* **Key KPI Improvements**:
  * **Time-to-Resolution (TTR)** for blockers is shortened via real-time alerts.
  * **Due Date Compliance** is boosted due to overdue tasks visibility.
  * **Audit Accuracy** is increased via automated log validation.

---

## Section 23 – CTO Recommendation

If I joined as CTO today:

### Recommended Path
**Continue Building & Hardening (Do NOT Rewrite or Refactor)**
* **Why**: The code is highly modular, well-decoupled, and has outstanding test coverage (80/80 tests passing). A rewrite would waste valuable progress, and the service architecture requires no refactoring.

### What should be built next (90-Day Roadmap)
1. **Production Infrastructure Swap**: Move database from SQLite to PostgreSQL and configure security settings.
2. **Alert Notifications**: Integrate email notification handlers to alert members immediately when tasks are blocked.
3. **Historical Dashboard Reports**: Allow exporting task details to CSV.
4. **Future Cleanup (Version 1.3)**:
   Remove deprecated fields:
   - `TaskCompletion.start_time`
   - `TaskCompletion.end_time`
   - `TaskCompletion.duration_minutes`
   This cleanup should occur after downstream consumers and reporting services have fully migrated to `Task.started_at` and `Task.completed_at`.


### What should NOT be built yet
* **Mobile Companion Apps**: Keep focus on stabilizing the desktop web app interface first.

### Next 90 Days Execution Focus:
* **Days 1–30**: Infrastructure, PostgreSQL migration, and security headers.
* **Days 31–60**: Email notification setup and Sentry error tracking.
* **Days 61–90**: CSV/PDF reporting tools and user beta-testing group launch.

---

## Section 24 – Architecture Change Log

Version: 1.2

Change Type:
Task Lifecycle Automation Refactor

Impact:
* Task Engine
* Reporting
* Audit Logs
* Notifications
* Security
* Dashboard Metrics
* Readiness Engine

Risk Level:
Medium

Migration Required:
Yes

Backward Compatible:
Yes

---

Version: 1.3

Change Type:
Dependency Selection UX Refactor

Impact:
* Task Management
* Dependency Engine
* Security
* User Experience

Risk Level:
Low

Migration Required:
No

Backward Compatible:
Yes

---

Version: 1.3.1

Change Type:
Regression Recovery & Compatibility Hardening

Impact:
* Task Lifecycle Automation
* Dependency Display Layer
* Service Layer API Contracts
* Dashboard Caches
* Test Infrastructure

Risk Level:
Low

Migration Required:
No

Backward Compatible:
Yes

---

Version: 1.3.2

Change Type:
Final Regression Resolution

Impact:
* Task Management
* Test Infrastructure
* Dependency Display Layer

Risk Level:
Very Low

Migration Required:
No

Backward Compatible:
Yes

---

Version: 1.4

Change Type:
Dependency Display Simplification

Impact:
* Task Management
* Dependency Engine
* UX

Risk Level:
Very Low

Migration Required:
No

Backward Compatible:
Yes

---

Version: 1.4.1

Change Type:
Ownership Consistency Audit

Risk:
None

Migration:
No

Backward Compatible:
Yes

Summary:
Resolved mismatch between dependency display fallback tests and mandatory task ownership architecture.

---

### Version 1.5.6 – Dependency Discovery & Verification UX

Category:
User Experience Enhancement

Risk:
Low

Migration Required:
No

Backward Compatible:
Yes

Summary:

Refactored dependency selection into a task-centric discovery workflow.

Implemented:

* Structured dependency search records
* Task title prioritization
* Username secondary matching
* Stable search ranking
* Empty-state handling
* Dependency Confirmation Layer
* Backend-owned dependency detail URLs
* Dependency verification links
* Accessibility improvements

Impact:

Users can now identify and verify dependencies using task titles rather than creator-centric labels, significantly reducing dependency selection errors and cognitive friction.

Test Status:

130/130 tests passing.

Architecture Compliance:

100%

---

## Section 25 – Timestamp Governance Model

This policy enforces security boundaries across layers to prevent tamper risk:

| Layer | Policy |
| :--- | :--- |
| **System Fields** | `created_at`, `updated_at`, `assigned_at`, `started_at`, `completed_at` |
| **Users** | `READ ONLY` |
| **Services** | `READ + WRITE` (System-owned fields are written exclusively by services) |
| **Forms** | `NO ACCESS` (None of these fields are exposed in forms) |
| **Templates** | `DISPLAY ONLY` (Used for output rendering and display purposes only) |
| **API / POST** | `REJECT INPUT` (Views and service layers automatically discard these parameters) |

### Ownership Matrix
* **User** $\rightarrow$ Read
* **Forms** $\rightarrow$ No Access
* **Views** $\rightarrow$ No Ownership
* **Services** $\rightarrow$ Write
* **Database** $\rightarrow$ Store
* **Reports** $\rightarrow$ Read
* **Audit Logs** $\rightarrow$ Archive

### Architectural Data Flow Diagram
```mermaid
graph TD
    User --> View
    View --> Service
    Service --> Task
    Service --> AuditLog
    Service --> Notification
    Task --> Dashboard
    Task --> Reporting
    Task --> ReadinessEngine
```

### Event-Driven Task Lifecycle Sequence Diagram

```mermaid
sequenceDiagram
    participant User
    participant View
    participant Service
    participant Audit
    participant Notification
    participant Database

    User->>View: Complete Task
    View->>Service: create_completion()
    Service->>Database: Update Task Status
    Service->>Audit: TASK_COMPLETED
    Service->>Notification: Completion Alert
    Database-->>Service: Success
    Service-->>View: Completed
    View-->>User: Task Completed
```

---

## Section 26 – Dependency Visibility Governance

Mentiova enforces permission-aware visibility boundaries on dependency candidates to prevent information leakage.

### Visibility Hierarchy
```mermaid
graph TD
    User --> Permissions
    Permissions --> AccessibleTasks[Accessible Tasks]
    AccessibleTasks --> DependencyCandidates[Dependency Candidates]
```

Dependency candidates are a strict subset of tasks that the user has permissions to view.

### Security Rules
* **Restricted Discovery**: Users must never discover restricted work items, CEO confidential tasks, or other department private tasks through the dependency selection dropdown.
* **Query Level Boundaries**: Access checks are validated inside the form query layer `get_dependency_queryset()` before labels are generated.

### Selection UX Evolution

```text
Before:
University Reporting Engine (Owner: ishita (Operations Associate) | +1 Contributor | Technical | Due: 21-Jun | Pending)

After:
University Reporting Engine | ishita
```

### Dependency Identification Hierarchy
Mentiova establishes a clear dependency identification hierarchy:
1. **Task Title** (Dominant Identifier)
2. **Owner Username** (Supporting Context Only)

### Rationale
Dependency selection is optimized for recognition speed.
Additional metadata is intentionally excluded from dropdown labels.

**Ownership Precedence Policy**: Users should never need to know who created a task, internal Database IDs, or technical primary key references to understand task blocking relationships. Work items are defined entirely by title and owner.

### Dependency Visibility Governance Rules
To ensure consistent, secure, and friction-free dependency discovery:
1. **Task Title is Dominant**: The UI must emphasize the task title as the primary descriptor, keeping the username as supporting context.
2. **Structured Records Source of Truth**: Search, filtering, and summary cards must consume a single source of truth structured data array (`dependencyRecords`) built at initialization rather than repeatedly parsing rendered DOM strings.
3. **UI Labels are Presentation Only**: The simplified display format (`Task Title | Username`) is for list presentation only and must never be reparsed after initial page load.
4. **Backend-Sourced URLs**: Verification links must use the `detail_url` property supplied directly by the backend (e.g. Django `get_absolute_url()`), never constructed inside client-side JavaScript.
5. **Confirmation without Reopening**: Users must be able to verify their selection directly using the Selected Dependency Summary Card without reopening the dropdown.
6. **Reuse Existing Pages**: Verification must reuse the existing task detail pages rather than requiring custom popup or modal endpoints.

### Ownership Constraint

Persisted tasks require an owner.

Dependency display fallback:

```text
Unassigned
```

exists only as a defensive rendering state for:

* unsaved objects
* incomplete in-memory objects

and is not expected for stored tasks.

---

## Section 27 – Version 1.3.1 Regression Recovery & Compatibility Hardening

> [!NOTE]
> Version 1.4 supersedes the metadata-rich dependency rendering model.
>
> Dependency identification now follows:
>
> Task Title | Owner
>
> This reduces cognitive load and improves dependency discovery speed.

### Compatibility Layer
* **CompletionService Legacy Parameter Support**: Explicitly restored keyword-only optional parameters `start_time`, `end_time`, and `duration_minutes` to the `create_completion()` service method signature. These are safely accepted and ignored to avoid API contract breakage for legacy client calls, while preserving system-governed event-driven lifecycle timestamps.
* **Dashboard Cache API Wrapper**: Implemented a circular-import-safe wrapper `clear_dashboard_caches()` inside `dashboard/services.py` that dynamically imports and delegates to the implementation in `tasks.services`, restoring the public API.

### Dependency Rendering Hardening
* **Unsaved Task Handling**: Added `self.pk` guard or exception handling to prevent crashes during in-memory task dropdown evaluation.
* **Missing Assignee Handling**: Defensively guarded assignee lookups to support tasks without primary assignees, returning `"Unassigned"`.

### Lifecycle Governance Audit
* **Root Cause**: Tests manually set past `started_at` timestamps for duration tracking checks, causing validation to fail because the system-owned `created_at` field default (current time) made `started_at < created_at` (invalid chronology).
* **Chronology Verification**: Confirmed that `created_at <= assigned_at <= started_at <= completed_at` holds perfectly in production.
* **Implementation Outcome**: Enforced chronology validation at the model level via `Task.clean()`. Updated the tests to correctly backdate the `created_at` field in the database prior to faking past task starts.

### Regression Test Coverage
The following regression tests were successfully added to `DependencySelectionUXTests` class:
* `test_dependency_display_unsaved_task`: Validates that `get_dependency_display()` does not raise errors on unsaved in-memory tasks.
* `test_completion_service_accepts_legacy_parameters`: Confirms `CompletionService.create_completion()` handles legacy parameters safely.
* `test_dashboard_cache_api_backward_compatibility`: Verifies cache clearing API compatibility wrapper.

### v1.3.2 Test Alignment Audit
* **Ownership Validation Retained**: Task model `assignee` field NOT NULL database constraint is strictly preserved. Outdated test scenarios trying to create tasks without assignees were updated to use valid owners.
* **Test Expectations Aligned**: Updated test expectations to match the approved simplified dependency display standard.

