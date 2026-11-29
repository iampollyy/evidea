import type { Meta, StoryObj } from '@storybook/react-vite';

import { clinicalCasesMock } from '@/shared/mocks/clinicalCases.mock';
import { ClinicalCaseRow } from './ClinicalCaseRow';

const [analyzed, failed, inProgress, notAnalyzed] = clinicalCasesMock;

const meta = {
  title: 'Atoms/ClinicalCaseRow',
  component: ClinicalCaseRow,
  args: {
    ...analyzed,
    name: 'clinical-case',
    checked: false,
    onSelect: () => {},
  },
  argTypes: {
    status: {
      control: 'select',
      options: ['analyzed', 'inProgress', 'failed', 'notAnalyzed'],
    },
  },
  decorators: [
    (Story) => (
      <ul style={{ margin: 0, padding: 0 }}>
        <Story />
      </ul>
    ),
  ],
  tags: ['autodocs'],
} satisfies Meta<typeof ClinicalCaseRow>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Analyzed: Story = {};

export const Selected: Story = {
  args: { checked: true },
};

export const InProgress: Story = {
  args: inProgress,
};

export const Failed: Story = {
  args: failed,
};

export const NotAnalyzed: Story = {
  args: notAnalyzed,
};

export const NoLabTests: Story = {
  args: { ...notAnalyzed, labTestsCount: 0 },
};
