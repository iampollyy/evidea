import { ANAMNESIS_EMPTY_NOTE } from '@/constants/anamnesis.constants';
import { LAB_ORDER_BUTTON_COPY } from '@/constants/labOrders.constants';
import { LAB_REPORTS_SOURCE_NOTE } from '@/constants/labResults.constants';
import { PATIENT_PROFILE_TABS } from '@/constants/patientProfile.constants';
import type { PatientProfileProps, PatientProfileTab } from '@/shared/types/patientProfile.types';
import { Button } from '@/shared/ui/atoms/Button/Button';
import { Icon } from '@/shared/ui/atoms/Icon/Icon';
import { PatientBanner } from '@/shared/ui/components/PatientBanner/PatientBanner';
import { PatientProfileNav } from '@/shared/ui/components/PatientProfileNav/PatientProfileNav';
import { SectionCard } from '@/shared/ui/components/SectionCard/SectionCard';
import { AnamnesisForm } from '@/shared/ui/organisms/AnamnesisForm/AnamnesisForm';
import { LabOrderStatus } from '@/shared/ui/components/LabOrderStatus/LabOrderStatus';
import { DiagnosticAnalysis } from '@/shared/ui/organisms/DiagnosticAnalysis/DiagnosticAnalysis';
import { LabResultsTable } from '@/shared/ui/organisms/LabResultsTable/LabResultsTable';
import { PersonalInfoForm } from '@/shared/ui/organisms/PersonalInfoForm/PersonalInfoForm';
import { VitalSignsForm } from '@/shared/ui/organisms/VitalSignsForm/VitalSignsForm';
import { isPlainLeftClick } from '@/utils/isPlainLeftClick';
import styles from './PatientProfile.module.scss';

export function PatientProfile({
  activeTab,
  getTabHref,
  onTabNavigate,
  backHref,
  onBack,
  onNewCase,
  onCaseSelect,
  patient,
  isLoading = false,
  error,
  onRetry,
  personalInfo,
  vitalSigns,
  anamnesis,
  laboratory,
  diagnostics,
}: PatientProfileProps) {
  const navItems = PATIENT_PROFILE_TABS.map((tab) => ({ ...tab, href: getTabHref(tab.id) }));
  const { orders } = laboratory;
  const newCase = patient?.status === 'archived' ? undefined : onNewCase;

  return (
    <div className={styles.profile}>
      <a
        href={backHref}
        className={styles.back}
        onClick={(event) => {
          if (onBack && isPlainLeftClick(event)) onBack(event);
        }}
      >
        <Icon name="chevron_left" className={styles.backIcon} />
        Patients
      </a>

      {error && (
        <div className={styles.error} role="alert">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Try again
          </Button>
        </div>
      )}

      {isLoading && !patient && (
        <p className={styles.status} role="status">
          Loading patient…
        </p>
      )}

      {patient && (
        <>
          <PatientBanner patient={patient} onAddCase={newCase} />

          <PatientProfileNav
            items={navItems}
            activeId={activeTab}
            onNavigate={
              onTabNavigate && ((item, event) => onTabNavigate(item.id as PatientProfileTab, event))
            }
          />

          {activeTab === 'overview' && (
            <div className={styles.overview}>
              {personalInfo && <PersonalInfoForm {...personalInfo} />}
              <VitalSignsForm {...vitalSigns} />
            </div>
          )}

          {activeTab === 'anamnesis' &&
            (anamnesis ? (
              <div className={styles.overview}>
                <AnamnesisForm
                  key={anamnesis.caseId}
                  anamnesis={anamnesis.anamnesis}
                  isSaving={anamnesis.isSaving}
                  saveError={anamnesis.saveError}
                  fieldErrors={anamnesis.fieldErrors}
                  onSave={anamnesis.onSave}
                />
                {anamnesis.notice && (
                  <p className={styles.status} role="status">
                    {anamnesis.notice}
                  </p>
                )}
              </div>
            ) : (
              <SectionCard title="Anamnesis" icon="description">
                <div className={styles.empty}>
                  <p className={styles.status}>{ANAMNESIS_EMPTY_NOTE}</p>
                  {newCase && (
                    <Button icon={<Icon name="add" />} onClick={newCase}>
                      Add New Case
                    </Button>
                  )}
                </div>
              </SectionCard>
            ))}

          {activeTab === 'laboratory-tests' && (
            <div className={styles.overview}>
              {laboratory.error && (
                <p className={styles.error} role="alert">
                  {laboratory.error}
                </p>
              )}
              <LabOrderStatus
                order={orders.order}
                justCompleted={orders.justCompleted}
                statusError={orders.error}
                onReorder={orders.canOrder ? () => void orders.onOrder() : undefined}
              />
              <LabResultsTable
                results={laboratory.results}
                actions={
                  orders.canOrder && (
                    <Button
                      size="sm"
                      icon={<Icon name="biotech" />}
                      disabled={orders.isOrderOpen || orders.isSubmitting}
                      onClick={() => void orders.onOrder()}
                    >
                      {orders.isSubmitting
                        ? LAB_ORDER_BUTTON_COPY.submitting
                        : LAB_ORDER_BUTTON_COPY.idle}
                    </Button>
                  )
                }
              />
              <p className={styles.status}>{LAB_REPORTS_SOURCE_NOTE}</p>
            </div>
          )}

          {activeTab === 'diagnostics' && (
            <div className={styles.overview}>
              {diagnostics.error && (
                <p className={styles.error} role="alert">
                  {diagnostics.error}
                </p>
              )}
              <DiagnosticAnalysis cases={diagnostics.cases} onCaseSelect={onCaseSelect} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
