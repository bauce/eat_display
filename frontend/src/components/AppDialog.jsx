import { useEffect, useId, useRef } from "react";
import { X } from "lucide-react";

/**
 * Accessible native <dialog> wrapper following modern-web-guidance:
 * - Uses showModal() and closedby="any" (with pointerdown/pointerup fallback for Safari).
 * - Never adds redundant role="dialog" or aria-modal.
 * - Resets dialog.returnValue on close.
 */
export default function AppDialog({
  open,
  onClose,
  title,
  maxWidth = "760px",
  children,
  footer,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const handleClose = () => {
      dialog.returnValue = "";
      onClose?.();
    };
    dialog.addEventListener("close", handleClose);

    let cleanupFallback = null;
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      let pressedOutside = false;
      const isOutside = (e) => {
        const r = dialog.getBoundingClientRect();
        return (
          e.clientX < r.left ||
          e.clientX > r.right ||
          e.clientY < r.top ||
          e.clientY > r.bottom
        );
      };
      const onPointerDown = (e) => {
        pressedOutside = isOutside(e);
      };
      const onPointerUp = (e) => {
        if (pressedOutside && isOutside(e) && dialog.open) {
          dialog.close();
        }
        pressedOutside = false;
      };
      dialog.addEventListener("pointerdown", onPointerDown);
      dialog.addEventListener("pointerup", onPointerUp);
      cleanupFallback = () => {
        dialog.removeEventListener("pointerdown", onPointerDown);
        dialog.removeEventListener("pointerup", onPointerUp);
      };
    }

    return () => {
      dialog.removeEventListener("close", handleClose);
      cleanupFallback?.();
    };
  }, [onClose]);

  return (
    <dialog
      ref={dialogRef}
      closedby="any"
      aria-labelledby={titleId}
      className="app-dialog"
      style={{ maxWidth: `min(94vw, ${maxWidth})` }}
    >
      <div
        className="flex items-center justify-between gap-4 border-b px-5 py-4"
        style={{ borderColor: "var(--border-subtle)" }}
      >
        <h1 id={titleId} className="text-lg font-bold tracking-tight">
          {title}
        </h1>
        <button
          type="button"
          onClick={() => dialogRef.current?.close()}
          aria-label="关闭弹窗"
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border transition-colors hover:opacity-80"
          style={{
            borderColor: "var(--border-subtle)",
            backgroundColor: "var(--bg-card)",
          }}
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="scroller flex-1 overflow-y-auto px-5 py-4">{children}</div>

      {footer && (
        <div
          className="flex flex-wrap items-center justify-end gap-3 border-t px-5 py-3.5"
          style={{
            borderColor: "var(--border-subtle)",
            backgroundColor: "var(--bg-card)",
          }}
        >
          {footer}
        </div>
      )}
    </dialog>
  );
}
