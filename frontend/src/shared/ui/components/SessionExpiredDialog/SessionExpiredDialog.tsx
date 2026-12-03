import { SESSION_EXPIRED_COPY } from '@/constants/session.constants';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import { Modal } from '@/shared/ui/components/Modal/Modal';
import styles from './SessionExpiredDialog.module.scss';

export interface SessionExpiredDialogProps {
  onSignIn: () => void;
}

export function SessionExpiredDialog({ onSignIn }: SessionExpiredDialogProps) {
  return (
    <Modal label={SESSION_EXPIRED_COPY.title} dismissible={false} className={styles.dialog}>
      <div className={styles.body}>
        <Icon name="lock_clock" className={styles.icon} />
        <h2 className={styles.title}>{SESSION_EXPIRED_COPY.title}</h2>
        <p className={styles.text}>{SESSION_EXPIRED_COPY.text}</p>
        <Button onClick={onSignIn}>Sign in again</Button>
      </div>
    </Modal>
  );
}
