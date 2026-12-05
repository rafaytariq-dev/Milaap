import type { ComponentProps } from 'react';
import { cx } from './cx';

/** Urdu script: Nastaliq font, right-to-left with generous line height to prevent clipping. */
export function UrduText({ className, ...props }: ComponentProps<'span'>) {
  return (
    <span
      lang="ur"
      dir="rtl"
      className={cx('font-urdu inline-block leading-[2.1]', className)}
      {...props}
    />
  );
}

const ARABIC_SCRIPT = /[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]/;

/** True when `text` contains Urdu (Arabic-script) letters. */
export function hasUrdu(text: string): boolean {
  return ARABIC_SCRIPT.test(text);
}
