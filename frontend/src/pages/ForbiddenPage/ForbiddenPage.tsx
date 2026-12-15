import { PAGE_TITLES } from '@/constants/pageTitles.constants';
import { useDocumentTitle } from '@/shared/hooks/useDocumentTitle';
import type { ForbiddenPageProps } from '@/shared/types/pages.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import { Logo } from '@/shared/ui/atoms/Logo/Logo';
import styles from './ForbiddenPage.module.scss';

export function ForbiddenPage({ onGoHome }: ForbiddenPageProps) {
  useDocumentTitle(PAGE_TITLES.forbidden);

  return (
    <main className={styles.page}>
      <div className={styles.content}>
        <Logo tone="inverse" size="lg" tagline={null} />
        <div className={styles.card}>
          <Icon name="lock" className={styles.icon} />
          <h1 className={styles.title}>Access denied</h1>
          <p className={styles.text}>
            You do not have permission to view this page. It may belong to another role.
          </p>
          <Button size="lg" fullWidth onClick={onGoHome}>
            Go to Home
          </Button>
        </div>
      </div>
    </main>
  );
}
