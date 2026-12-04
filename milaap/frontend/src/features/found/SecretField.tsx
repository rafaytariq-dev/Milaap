import { useState, type ComponentProps } from 'react';
import { Button, TextField } from '../../components/ui';

/** A masked text field with a Show/Hide toggle, for private-fact answers. */
export function SecretField({
  label,
  error,
  hint,
  ...props
}: Omit<ComponentProps<typeof TextField>, 'type' | 'trailing'>) {
  const [visible, setVisible] = useState(false);
  return (
    <TextField
      label={label}
      hint={hint}
      error={error}
      type={visible ? 'text' : 'password'}
      autoComplete="off"
      spellCheck={false}
      trailing={
        <Button
          variant="secondary"
          aria-pressed={visible}
          aria-label={`${visible ? 'Hide' : 'Show'} answer`}
          onClick={() => {
            setVisible((shown) => !shown);
          }}
        >
          {visible ? 'Hide' : 'Show'}
        </Button>
      }
      {...props}
    />
  );
}
