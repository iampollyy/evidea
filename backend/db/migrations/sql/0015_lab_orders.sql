CREATE TABLE lab_orders (
    order_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id   UUID NOT NULL REFERENCES patients (patient_id) ON DELETE RESTRICT,
    ordered_by   UUID NOT NULL REFERENCES doctors_and_admin (doc_id) ON DELETE RESTRICT,
    status       VARCHAR(20) NOT NULL DEFAULT 'pending',
    scenario     VARCHAR(50),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at   TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    error_msg    TEXT,
    CONSTRAINT uq_lab_orders_order_patient UNIQUE (order_id, patient_id),
    CONSTRAINT chk_lab_orders_status
        CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    CONSTRAINT chk_lab_orders_completed_after_started
        CHECK (completed_at IS NULL OR started_at IS NULL OR completed_at >= started_at)
);

CREATE INDEX idx_lab_orders_patient_created ON lab_orders (patient_id, created_at DESC);
CREATE INDEX idx_lab_orders_ordered_by ON lab_orders (ordered_by);
CREATE INDEX idx_lab_orders_pending ON lab_orders (created_at) WHERE status = 'pending';
CREATE UNIQUE INDEX uq_lab_orders_one_open_per_patient ON lab_orders (patient_id)
    WHERE status IN ('pending', 'processing');

CREATE TABLE lab_order_panels (
    order_id UUID NOT NULL REFERENCES lab_orders (order_id) ON DELETE CASCADE,
    panel_id UUID NOT NULL REFERENCES lab_panels (panel_id) ON DELETE RESTRICT,
    PRIMARY KEY (order_id, panel_id)
);

CREATE INDEX idx_lab_order_panels_panel_id ON lab_order_panels (panel_id);

ALTER TABLE lab_reports ADD COLUMN order_id UUID;

ALTER TABLE lab_reports ADD CONSTRAINT fk_lab_reports_order
    FOREIGN KEY (order_id, patient_id) REFERENCES lab_orders (order_id, patient_id) ON DELETE RESTRICT;

CREATE INDEX idx_lab_reports_order_id ON lab_reports (order_id) WHERE order_id IS NOT NULL;

CREATE OR REPLACE FUNCTION check_lab_order_transition()
RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT (
        (OLD.status = 'pending' AND NEW.status IN ('processing', 'failed'))
        OR (OLD.status = 'processing' AND NEW.status IN ('completed', 'failed'))
    ) THEN
        RAISE EXCEPTION 'lab order % cannot change status from % to %',
            OLD.order_id, OLD.status, NEW.status
            USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.status = 'processing' AND NEW.started_at IS NULL THEN
        NEW.started_at := now();
    END IF;
    IF NEW.status IN ('completed', 'failed') AND NEW.completed_at IS NULL THEN
        NEW.completed_at := now();
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_lab_orders_status_transition
    BEFORE UPDATE OF status ON lab_orders
    FOR EACH ROW
    WHEN (OLD.status IS DISTINCT FROM NEW.status)
    EXECUTE FUNCTION check_lab_order_transition();

GRANT SELECT, INSERT, UPDATE ON lab_orders, lab_order_panels TO app_write;
GRANT ALL ON lab_orders, lab_order_panels TO admin;
