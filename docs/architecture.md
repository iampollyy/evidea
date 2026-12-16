# System architecture

EVIDEA is a single-deployment web application. The browser serves the React frontend and sends API
requests through the same-origin nginx proxy. The FastAPI API and the worker use PostgreSQL;
the worker claims queued prediction runs, performs inference, and writes results back to the
database. The same worker also plays the external laboratory system: it fulfils queued lab orders
and writes the lab reports. Uploaded images use the shared storage volume. SMTP delivery is external in production
and routed to Mailpit during local development.

## Components

```mermaid
flowchart LR
    Clinician[Clinician browser]
    Admin[Administrator browser]
    Web[Nginx + React frontend]
    API[FastAPI REST API]
    DB[(PostgreSQL)]
    Worker[Worker: predictions + simulated lab]
    Storage[(Image storage volume)]
    SMTP[SMTP server]
    Mailpit[Mailpit - local only]

    Clinician --> Web
    Admin --> Web
    Web -->|/api/v1| API
    API --> DB
    API --> Storage
    API -->|invitation email| SMTP
    SMTP -. local development .-> Mailpit
    DB -->|pending prediction runs, lab orders| Worker
    Worker -->|hypotheses, explanations, lab reports| DB
```

## Prediction request lifecycle

```mermaid
sequenceDiagram
    actor Clinician
    participant API as FastAPI API
    participant DB as PostgreSQL
    participant Worker as Prediction worker

    Clinician->>API: POST /api/v1/cases/{caseId}/prediction-runs
    API->>DB: Store de-identified input snapshot and pending run
    API-->>Clinician: 202 Accepted + Location + Retry-After
    Worker->>DB: Claim pending run
    Worker->>Worker: Run active model
    Worker->>DB: Save status, ranked hypotheses, explanations
    Clinician->>API: GET /api/v1/prediction-runs/{runId}
    API->>DB: Read run and hypotheses
    API-->>Clinician: Current run result
```

The prediction snapshot excludes patient names, email addresses, and phone numbers. Prediction
results are decision support only; they do not replace clinician judgment.

The worker runs the trained model when `MODEL_PATH` points to an exported artifact, otherwise a
deterministic demo stub. The [model card](model-card.md) describes the trained model: its data,
metrics, explanations and limitations.

## Lab order lifecycle

Lab results come from the laboratory system, not from the clinician. In EVIDEA the worker simulates
that system, so a patient created during a demo gets realistic lab data in a few seconds.

```mermaid
sequenceDiagram
    actor Clinician
    participant API as FastAPI API
    participant DB as PostgreSQL
    participant Lab as Worker (simulated lab)

    Clinician->>API: POST /api/v1/patients/{patientId}/lab-orders
    API->>DB: Store pending order with every active panel
    API-->>Clinician: 202 Accepted + Location + Retry-After
    Lab->>DB: After LAB_ACCEPT_SECONDS: claim order, pick outcome, status processing
    Lab->>DB: After LAB_TURNAROUND_SECONDS: one report per panel, status completed
    Clinician->>API: GET /api/v1/lab-orders/{orderId}
    API-->>Clinician: Current order status
```

The lab chooses the outcome itself; the API never returns it. A patient with no lab reports also
receives archive draws from 180 and 60 days earlier, so the history shows a trend. A new clinical
case attaches every lab report of the patient, as before.

## Data architecture

The operational database contains application/authentication data, patient and case records, model
metadata, prediction results, and reference catalogs. The ML model is trained offline; production
stores model metadata and uses the configured artifact location rather than storing training data
in the operational database.

See the [data dictionary](../backend/docs/docs_db/data-dictionary.md) for database layers and table
details, the [ER diagram](../backend/docs/diagrams/EHR_Polina_Trybialustava.jpg) for relationships,
and [database versioning](../backend/docs/docs_db/versioning.md) for migration rules.
