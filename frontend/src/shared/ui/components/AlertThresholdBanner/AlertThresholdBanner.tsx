import { ALERT_THRESHOLD_NOTICE } from '@/constants/predictionResults.constants';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import styles from './AlertThresholdBanner.module.scss';

export interface AlertThresholdBannerProps {
  className?: string;
}

export function AlertThresholdBanner({ className }: AlertThresholdBannerProps) {
  const classes = [styles.banner, className].filter(Boolean).join(' ');

  return (
    <div className={classes} role="status">
      <Icon name="verified" className={styles.icon} />
      <p className={styles.text}>
        <strong className={styles.title}>{ALERT_THRESHOLD_NOTICE.title}</strong>{' '}
        {ALERT_THRESHOLD_NOTICE.text}
      </p>
    </div>
  );
}
