import type { Meta, StoryObj } from '@storybook/react-vite';
import type { MouseEvent } from 'react';
import { fn } from 'storybook/test';

import { clinicalCasesMock } from '@/shared/mocks/clinicalCases.mock';
import { clinicianUserMock } from '@/shared/mocks/currentUser.mock';
import { doctorNavItemsMock } from '@/shared/mocks/doctorNav.mock';
import { labOrderMock, labOrderSectionMock } from '@/shared/mocks/labOrders.mock';
import { labResultsMock } from '@/shared/mocks/labResults.mock';
import {
  anamnesisMock,
  patientBannerMock,
  personalInfoMock,
  vitalSignsMeasuredAtMock,
  vitalSignsMock,
} from '@/shared/mocks/patientProfile.mock';
import { WorkspaceLayout } from '@/shared/ui/organisms/WorkspaceLayout/WorkspaceLayout';
import type { PatientProfileTab } from '@/shared/types/patientProfile.types';
import { toPendingLabResults } from '@/utils/labOrders';
import { PatientProfile } from './PatientProfile';

const personalInfo = {
  values: personalInfoMock,
  isEditing: false,
  onEdit: fn(),
  onCancel: fn(),
  onSave: fn(),
};

const meta = {
  title: 'Organisms/PatientProfile',
  component: PatientProfile,
  args: {
    activeTab: 'overview',
    getTabHref: (tab: PatientProfileTab) => `#${tab}`,
    onTabNavigate: fn((_tab: PatientProfileTab, event: MouseEvent<HTMLAnchorElement>) =>
      event.preventDefault(),
    ),
    backHref: '#patients',
    onBack: fn((event: MouseEvent<HTMLAnchorElement>) => event.preventDefault()),
    patient: patientBannerMock,
    onRetry: fn(),
    personalInfo,
    vitalSigns: {
      vitals: vitalSignsMock,
      measuredAt: vitalSignsMeasuredAtMock,
      isEditing: false,
      canEdit: false,
    },
    anamnesis: {
      caseId: 'case-0142',
      anamnesis: anamnesisMock,
      isSaving: false,
      saveError: null,
      fieldErrors: {},
      notice: null,
      onSave: fn(),
    },
    laboratory: { results: labResultsMock, error: null, orders: labOrderSectionMock },
    diagnostics: { cases: clinicalCasesMock, error: null },
    onNewCase: fn(),
    onCaseSelect: fn(),
  },
  decorators: [
    (Story) => (
      <WorkspaceLayout
        user={clinicianUserMock}
        navItems={doctorNavItemsMock}
        activeNavId={doctorNavItemsMock[0].id}
        homeHref={doctorNavItemsMock[0].href}
        onSignOut={fn()}
      >
        <Story />
      </WorkspaceLayout>
    ),
  ],
  parameters: {
    layout: 'fullscreen',
  },
  tags: ['autodocs'],
} satisfies Meta<typeof PatientProfile>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Overview: Story = {};

export const EditingPersonalInfo: Story = {
  args: {
    personalInfo: { ...personalInfo, isEditing: true },
  },
};

export const Anamnesis: Story = {
  args: {
    activeTab: 'anamnesis',
  },
};

export const AnamnesisWithoutCase: Story = {
  args: {
    activeTab: 'anamnesis',
    anamnesis: null,
  },
};

export const LaboratoryTests: Story = {
  args: {
    activeTab: 'laboratory-tests',
  },
};

export const LaboratoryOrderInProgress: Story = {
  args: {
    activeTab: 'laboratory-tests',
    laboratory: {
      results: [...toPendingLabResults(labOrderMock), ...labResultsMock],
      error: null,
      orders: { ...labOrderSectionMock, order: labOrderMock, isOrderOpen: true },
    },
  },
};

export const DiagnosticAnalysis: Story = {
  args: {
    activeTab: 'diagnostics',
  },
};

export const Loading: Story = {
  args: {
    patient: null,
    personalInfo: null,
    isLoading: true,
  },
};

export const LoadError: Story = {
  args: {
    patient: null,
    personalInfo: null,
    error: 'Patient not found.',
  },
};
