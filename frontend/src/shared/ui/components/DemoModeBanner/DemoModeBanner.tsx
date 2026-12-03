import { DEMO_MODE_NOTICE } from '@/constants/predictionResults.constants';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import styles from './DemoModeBanner.module.scss';

export interface DemoModeBannerProps {
  className?: string;
}

export function DemoModeBanner({ className }: DemoModeBannerProps) {
  const classes = [styles.banner, className].filter(Boolean).join(' ');

  return (
    <div className={classes} role="note" aria-label="Demo mode">
      <Icon name="science" className={styles.icon} />
      <p className={styles.text}>
        <strong className={styles.title}>{DEMO_MODE_NOTICE.title}</strong> {DEMO_MODE_NOTICE.text}
      </p>
    </div>
  );
}
