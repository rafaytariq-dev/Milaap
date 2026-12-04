import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import {
  Button,
  Card,
  Checkbox,
  ConfirmDialog,
  EmptyState,
  ErrorState,
  hasUrdu,
  PageHeader,
  Pagination,
  SelectField,
  Skeleton,
  StatusChip,
  TextArea,
  TextField,
  UrduText,
} from '.';

describe('Button', () => {
  it('renders variants, disabled and loading states', async () => {
    const onClick = vi.fn();
    const { rerender } = render(
      <Button variant="danger" onClick={onClick}>
        Delete
      </Button>,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    expect(onClick).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button')).toHaveAttribute('type', 'button');

    rerender(
      <Button loading loadingText="Deleting…" onClick={onClick}>
        Delete
      </Button>,
    );
    const busy = screen.getByRole('button', { name: 'Deleting…' });
    expect(busy).toBeDisabled();
    expect(busy).toHaveAttribute('aria-busy', 'true');

    rerender(
      <Button variant="ghost" disabled>
        Ghost
      </Button>,
    );
    expect(screen.getByRole('button', { name: 'Ghost' })).toBeDisabled();
  });
});

describe('form controls', () => {
  it('TextField wires label, hint and error', () => {
    render(<TextField label="Name" hint="As the person says it" error="Enter a name." />);
    const input = screen.getByLabelText('Name');
    expect(input).toHaveAccessibleDescription('As the person says it Enter a name.');
    expect(input).toHaveAttribute('aria-invalid', 'true');
  });

  it('TextField without error is valid and can be disabled', () => {
    render(<TextField label="Village" disabled requiredMark />);
    const input = screen.getByLabelText(/Village/);
    expect(input).not.toHaveAttribute('aria-invalid');
    expect(input).toBeDisabled();
  });

  it('TextArea wires label, hint, error and disabled', () => {
    render(<TextArea label="Notes" hint="Optional" error="Too long." disabled />);
    const textarea = screen.getByLabelText('Notes');
    expect(textarea).toHaveAccessibleDescription('Optional Too long.');
    expect(textarea).toBeDisabled();
  });

  it('SelectField renders a placeholder and options', async () => {
    const onChange = vi.fn();
    render(
      <SelectField
        label="Camp"
        placeholder="All camps"
        error="Choose a camp."
        options={[
          { value: 'a', label: 'Dadu' },
          { value: 'b', label: 'Johi' },
        ]}
        onChange={onChange}
      />,
    );
    const select = screen.getByLabelText('Camp');
    expect(select).toHaveAccessibleDescription('Choose a camp.');
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual([
      'All camps',
      'Dadu',
      'Johi',
    ]);
    await userEvent.selectOptions(select, 'b');
    expect(onChange).toHaveBeenCalled();
  });

  it('SelectField can be disabled', () => {
    render(<SelectField label="Role" options={[]} disabled />);
    expect(screen.getByLabelText('Role')).toBeDisabled();
  });

  it('Checkbox wires label, hint, error and disabled', async () => {
    const { rerender } = render(<Checkbox label="Children only" hint="Under 18" />);
    const box = screen.getByRole('checkbox', { name: 'Children only' });
    expect(box).toHaveAccessibleDescription('Under 18');
    await userEvent.click(box);
    expect(box).toBeChecked();

    rerender(<Checkbox label="Children only" error="Required." disabled />);
    expect(screen.getByRole('checkbox')).toHaveAccessibleDescription('Required.');
    expect(screen.getByRole('checkbox')).toBeDisabled();
  });
});

describe('display components', () => {
  it('Card with a title is a labelled region', () => {
    render(
      <Card title="Details" actions={<Button>Edit</Button>}>
        body
      </Card>,
    );
    expect(screen.getByRole('region', { name: 'Details' })).toHaveTextContent('body');
    expect(screen.getByRole('button', { name: 'Edit' })).toBeInTheDocument();
  });

  it('PageHeader renders a level-1 heading with extras', () => {
    render(
      <PageHeader
        eyebrow="FP-0001"
        title="Ali"
        description="In care"
        actions={<Button>Act</Button>}
      />,
    );
    expect(screen.getByRole('heading', { level: 1, name: 'Ali' })).toBeInTheDocument();
    expect(screen.getByText('FP-0001')).toBeInTheDocument();
    expect(screen.getByText('In care')).toBeInTheDocument();
  });

  it('StatusChip renders every tone', () => {
    const tones = ['neutral', 'info', 'ok', 'warn', 'danger'] as const;
    render(
      <>
        {tones.map((tone) => (
          <StatusChip key={tone} tone={tone}>
            {tone}
          </StatusChip>
        ))}
      </>,
    );
    for (const tone of tones) expect(screen.getByText(tone)).toBeInTheDocument();
  });

  it('EmptyState shows a title, description and action', () => {
    render(
      <EmptyState
        title="Nobody yet"
        description="Register someone."
        action={<Button>Go</Button>}
      />,
    );
    expect(screen.getByRole('heading', { name: 'Nobody yet' })).toBeInTheDocument();
    expect(screen.getByText('Register someone.')).toBeInTheDocument();
  });

  it('ErrorState is an alert with a retry button', async () => {
    const onRetry = vi.fn();
    render(<ErrorState message="Network down" onRetry={onRetry} />);
    expect(screen.getByRole('alert')).toHaveTextContent('Network down');
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('Skeleton is a status with a label', () => {
    render(<Skeleton lines={2} label="Loading people…" />);
    expect(screen.getByRole('status')).toHaveTextContent('Loading people…');
  });

  it('UrduText is right-to-left Urdu', () => {
    render(<UrduText>محمد علی</UrduText>);
    const text = screen.getByText('محمد علی');
    expect(text).toHaveAttribute('dir', 'rtl');
    expect(text).toHaveAttribute('lang', 'ur');
    expect(text).toHaveClass('font-urdu');
    expect(hasUrdu('محمد')).toBe(true);
    expect(hasUrdu('Muhammad')).toBe(false);
  });
});

describe('Pagination', () => {
  it('shows the range and moves between pages', async () => {
    const onPageChange = vi.fn();
    const { rerender } = render(
      <Pagination page={1} pageSize={20} total={45} onPageChange={onPageChange} />,
    );
    expect(screen.getByText('Showing 1–20 of 45')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Next' }));
    expect(onPageChange).toHaveBeenCalledWith(2);

    rerender(<Pagination page={3} pageSize={20} total={45} onPageChange={onPageChange} />);
    expect(screen.getByText('Showing 41–45 of 45')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled();

    rerender(<Pagination page={1} pageSize={20} total={0} onPageChange={onPageChange} />);
    expect(screen.getByText('No results')).toBeInTheDocument();
  });
});

function DialogHarness({ onConfirm, busy = false }: { onConfirm: () => void; busy?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        onClick={() => {
          setOpen(true);
        }}
      >
        Open
      </Button>
      <ConfirmDialog
        open={open}
        title="Delete this fact?"
        description="Families will no longer be asked about it."
        confirmLabel="Delete"
        tone="danger"
        busy={busy}
        error={busy ? null : 'Server said no.'}
        onConfirm={onConfirm}
        onCancel={() => {
          setOpen(false);
        }}
      >
        <TextField label="Reason" />
      </ConfirmDialog>
    </>
  );
}

describe('ConfirmDialog', () => {
  it('opens labelled, traps focus, confirms and closes on Escape', async () => {
    const onConfirm = vi.fn();
    const user = userEvent.setup();
    render(<DialogHarness onConfirm={onConfirm} />);
    const opener = screen.getByRole('button', { name: 'Open' });

    await user.click(opener);
    const dialog = screen.getByRole('dialog', { name: 'Delete this fact?' });
    expect(dialog).toHaveAccessibleDescription('Families will no longer be asked about it.');
    expect(screen.getByRole('alert')).toHaveTextContent('Server said no.');
    const reason = screen.getByLabelText('Reason');
    expect(reason).toHaveFocus();

    await user.tab();
    expect(screen.getByRole('button', { name: 'Cancel' })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole('button', { name: 'Delete' })).toHaveFocus();
    await user.tab();
    expect(reason).toHaveFocus();
    await user.tab({ shift: true });
    expect(screen.getByRole('button', { name: 'Delete' })).toHaveFocus();

    await user.click(screen.getByRole('button', { name: 'Delete' }));
    expect(onConfirm).toHaveBeenCalledTimes(1);

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });

  it('cannot be cancelled while busy', async () => {
    const user = userEvent.setup();
    render(<DialogHarness onConfirm={vi.fn()} busy />);
    await user.click(screen.getByRole('button', { name: 'Open' }));
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled();
    await user.keyboard('{Escape}');
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });
});
