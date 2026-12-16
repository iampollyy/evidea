import { LAB_ORDER_STATUS_COPY } from '@/constants/labOrders.constants';
import type { LabOrder } from '@/shared/types/labOrders.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import { Spinner } from '@/shared/ui/atoms/Spinner/Spinner';
import styles from './LabOrderStatus.module.scss';

export interface LabOrderStatusProps {
  order: LabOrder | null;
  justCompleted?: boolean;
  statusError?: string | null;
  onReorder?: () => void;
  className?: string;
}

function reportCount(count: number) {
  return `${count} ${count === 1 ? 'report' : 'reports'}`;
}

export function LabOrderStatus({
  order,
  justCompleted = false,
  statusError,
  onReorder,
  className,
}: LabOrderStatusProps) {
  const classes = (tone: string) =>
    [styles.status, styles[tone], className].filter(Boolean).join(' ');

  if (statusError) {
    return (
      <p className={classes('error')} role="alert">
        <Icon name="error" className={styles.icon} />
        <span className={styles.text}>{statusError}</span>
      </p>
    );
  }

  if (!order) return null;

  if (order.status === 'pending' || order.status === 'processing') {
    return (
      <p className={classes('info')} role="status">
        <Spinner size="sm" label="Lab order in progress" />
        <span className={styles.text}>{LAB_ORDER_STATUS_COPY.open}</span>
      </p>
    );
  }

  if (order.status === 'failed') {
    return (
      <div className={classes('error')} role="alert">
        <Icon name="error" className={styles.icon} />
        <span className={styles.text}>
          <strong>{LAB_ORDER_STATUS_COPY.failed}</strong>
          {order.errorMessage && ` ${order.errorMessage}`}
        </span>
        {onReorder && (
          <Button variant="secondary" size="sm" icon={<Icon name="refresh" />} onClick={onReorder}>
            Order Again
          </Button>
        )}
      </div>
    );
  }

  if (!justCompleted) return null;

  return (
    <p className={classes('success')} role="status">
      <Icon name="check_circle" className={styles.icon} />
      <span className={styles.text}>
        {LAB_ORDER_STATUS_COPY.completed} {reportCount(order.reportCount)} added.
      </span>
    </p>
  );
}
