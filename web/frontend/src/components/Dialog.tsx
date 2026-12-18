import { useEffect, useId, useRef, type ReactNode } from "react";
import { Button } from "./Button";

/** Native modal dialog: the browser traps focus, closes on Escape and gives focus back. Children mount only while open. */
export function Dialog({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current!;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className="dialog" aria-labelledby={id} onClose={onClose} onClick={(e) => e.target === ref.current && ref.current?.close()}>
      <div className="dialog-box">
        <header><h2 id={id}>{title}</h2><Button variant="quiet" onClick={() => ref.current?.close()}>Close</Button></header>
        {open && children}
      </div>
    </dialog>
  );
}
