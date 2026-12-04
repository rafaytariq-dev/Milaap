import { useId, type ComponentProps } from 'react';
import { TextField } from '../../components/ui';
import { useFactTopics } from './api';

/** Topic input with the suggested topics offered as choices; any topic can still be typed. */
export function TopicField(props: Omit<ComponentProps<typeof TextField>, 'list'>) {
  const listId = useId();
  const { data: topics = [] } = useFactTopics();
  return (
    <>
      <TextField list={listId} autoComplete="off" {...props} />
      <datalist id={listId}>
        {topics.map((topic) => (
          <option key={topic} value={topic} />
        ))}
      </datalist>
    </>
  );
}
