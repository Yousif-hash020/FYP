import React, {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { AlertTriangle, X } from "lucide-react";

type OverlayEntry = {
  id: string;
  onEscape: () => void;
};

const overlayStack: OverlayEntry[] = [];
let savedScrollTop: number | null = null;
let savedWindowScrollY: number | null = null;
let savedBodyOverflow: string | null = null;
let savedContainerOverflow: string | null = null;

function getScrollContainer(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-np-scroll-container="true"]');
}

function lockBackgroundScroll() {
  if (overlayStack.length !== 1) return;
  const container = getScrollContainer();
  savedScrollTop = container ? container.scrollTop : null;
  savedWindowScrollY = window.scrollY;
  savedBodyOverflow = document.body.style.overflow;
  document.body.style.overflow = "hidden";
  if (container) {
    savedContainerOverflow = container.style.overflowY;
    container.style.overflowY = "hidden";
  }
}

function unlockBackgroundScroll() {
  if (overlayStack.length !== 0) return;
  const container = getScrollContainer();
  document.body.style.overflow = savedBodyOverflow ?? "";
  if (container) {
    container.style.overflowY = savedContainerOverflow ?? "";
  }
  const restoreTop = savedScrollTop;
  const restoreY = savedWindowScrollY;
  savedScrollTop = null;
  savedWindowScrollY = null;
  savedBodyOverflow = null;
  savedContainerOverflow = null;

  requestAnimationFrame(() => {
    if (container && restoreTop !== null && container.scrollTop !== restoreTop) {
      container.scrollTop = restoreTop;
    }
    if (restoreY !== null && window.scrollY !== restoreY) {
      window.scrollTo(window.scrollX, restoreY);
    }
  });
}

function getFocusableElements(root: HTMLElement | null): HTMLElement[] {
  if (!root) return [];
  const selectors = [
    'a[href]',
    'button:not([disabled])',
    'textarea:not([disabled])',
    'input:not([disabled]):not([type="hidden"])',
    'select:not([disabled])',
    '[tabindex]:not([tabindex="-1"])',
  ].join(",");
  return Array.from(root.querySelectorAll<HTMLElement>(selectors)).filter(
    (el) => !el.hasAttribute("disabled") && el.getAttribute("aria-hidden") !== "true",
  );
}

function useOverlayBehavior({
  isOpen,
  onAttemptClose,
  panelRef,
  returnFocusTo,
}: {
  isOpen: boolean;
  onAttemptClose: () => void;
  panelRef: React.RefObject<HTMLDivElement | null>;
  returnFocusTo?: HTMLElement | null;
}) {
  const overlayId = useId();
  const attemptCloseRef = useRef(onAttemptClose);
  attemptCloseRef.current = onAttemptClose;

  useEffect(() => {
    if (!isOpen) return;

    const triggerEl =
      returnFocusTo ?? (document.activeElement as HTMLElement | null);

    const entry: OverlayEntry = {
      id: overlayId,
      onEscape: () => attemptCloseRef.current(),
    };
    overlayStack.push(entry);
    lockBackgroundScroll();

    const focusTimer = requestAnimationFrame(() => {
      const panel = panelRef.current;
      if (!panel) return;
      if (panel.contains(document.activeElement)) return;
      const focusable = getFocusableElements(panel);
      const preferred =
        focusable.find(
          (el) => el.tagName === "TEXTAREA" || el.tagName === "INPUT" || el.tagName === "SELECT",
        ) ??
        focusable[0] ??
        panel;
      preferred.focus({ preventScroll: true });
    });

    const handleKeyDown = (event: KeyboardEvent) => {
      const top = overlayStack[overlayStack.length - 1];
      if (!top || top.id !== overlayId) return;

      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        top.onEscape();
        return;
      }

      if (event.key === "Tab") {
        const panel = panelRef.current;
        if (!panel) return;
        const focusable = getFocusableElements(panel);
        if (focusable.length === 0) {
          event.preventDefault();
          panel.focus({ preventScroll: true });
          return;
        }
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        const active = document.activeElement as HTMLElement | null;
        if (event.shiftKey) {
          if (!active || active === first || !panel.contains(active)) {
            event.preventDefault();
            last.focus({ preventScroll: true });
          }
        } else if (!active || active === last || !panel.contains(active)) {
          event.preventDefault();
          first.focus({ preventScroll: true });
        }
      }
    };

    document.addEventListener("keydown", handleKeyDown, true);

    return () => {
      cancelAnimationFrame(focusTimer);
      document.removeEventListener("keydown", handleKeyDown, true);
      const idx = overlayStack.findIndex((item) => item.id === overlayId);
      if (idx !== -1) {
        overlayStack.splice(idx, 1);
      }
      unlockBackgroundScroll();
      if (triggerEl && triggerEl.isConnected && typeof triggerEl.focus === "function") {
        requestAnimationFrame(() => {
          triggerEl.focus({ preventScroll: true });
        });
      }
    };
  }, [isOpen, overlayId, panelRef, returnFocusTo]);
}

function UnsavedChangesPrompt({
  onKeepEditing,
  onDiscard,
}: {
  onKeepEditing: () => void;
  onDiscard: () => void;
}) {
  return (
    <div
      role="alertdialog"
      aria-label="Discard unsaved changes"
      className="mx-5 sm:mx-6 mt-3 rounded-lg border border-[#FBBF24]/50 bg-[#FBBF24]/12 p-3.5 flex flex-wrap items-center justify-between gap-3 text-[13px] shrink-0"
    >
      <div className="flex items-center gap-2 text-[#FBBF24] font-medium">
        <AlertTriangle className="h-4 w-4 shrink-0" />
        <span>You have unsaved changes. Discard them and close?</span>
      </div>
      <div className="flex items-center gap-2 ml-auto">
        <button
          type="button"
          onClick={onKeepEditing}
          className="np-btn np-btn-sm np-btn-secondary"
        >
          Keep Editing
        </button>
        <button
          type="button"
          onClick={onDiscard}
          className="np-btn np-btn-sm np-btn-danger font-semibold"
        >
          Discard &amp; Close
        </button>
      </div>
    </div>
  );
}

export function ViewportModal({
  isOpen = true,
  title,
  subtitle,
  icon,
  ariaLabel,
  onClose,
  closeLabel = "Close dialog",
  maxWidthClass = "max-w-lg",
  borderClass = "border-[#303D52]",
  hasUnsavedChanges = false,
  closeOnBackdrop = true,
  returnFocusTo,
  headerExtra,
  footer,
  children,
}: {
  isOpen?: boolean;
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  ariaLabel?: string;
  onClose: () => void;
  closeLabel?: string;
  maxWidthClass?: string;
  borderClass?: string;
  hasUnsavedChanges?: boolean;
  closeOnBackdrop?: boolean;
  returnFocusTo?: HTMLElement | null;
  headerExtra?: ReactNode;
  footer?: ReactNode | ((ctx: { requestClose: () => void }) => ReactNode);
  children: ReactNode;
}) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  const titleId = useId();
  const [confirmDiscard, setConfirmDiscard] = useState(false);

  const attemptClose = useCallback(() => {
    if (hasUnsavedChanges) {
      setConfirmDiscard(true);
      return;
    }
    setConfirmDiscard(false);
    onClose();
  }, [hasUnsavedChanges, onClose]);

  useEffect(() => {
    if (!hasUnsavedChanges) {
      setConfirmDiscard(false);
    }
  }, [hasUnsavedChanges]);

  useOverlayBehavior({
    isOpen,
    onAttemptClose: attemptClose,
    panelRef,
    returnFocusTo,
  });

  if (!isOpen || typeof document === "undefined") return null;

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={ariaLabel}
      aria-labelledby={ariaLabel ? undefined : titleId}
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0D101B]/80 backdrop-blur-sm p-3 sm:p-4"
      onMouseDown={(e) => {
        if (closeOnBackdrop && e.target === e.currentTarget) {
          attemptClose();
        }
      }}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className={`np-modal w-full ${maxWidthClass} ${borderClass} max-h-[90dvh] flex flex-col p-0 overflow-hidden focus:outline-none`}
      >
        <header className="flex items-start justify-between gap-3 border-b border-[#303D52] px-5 sm:px-6 py-4 shrink-0 bg-[#151D2E]">
          <div className="flex items-start gap-2.5 min-w-0">
            {icon && <span className="shrink-0 mt-0.5">{icon}</span>}
            <div className="min-w-0">
              <h2 id={titleId} className="np-section-title break-words">
                {title}
              </h2>
              {subtitle && (
                <div className="text-[13px] text-[#B8C4D6] mt-0.5">{subtitle}</div>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {headerExtra}
            <button
              type="button"
              onClick={attemptClose}
              className="p-2 hover:bg-[#202C42] rounded-lg text-[#B8C4D6] hover:text-[#F1F5F9] transition-colors"
              aria-label={closeLabel}
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </header>

        {confirmDiscard && (
          <UnsavedChangesPrompt
            onKeepEditing={() => setConfirmDiscard(false)}
            onDiscard={() => {
              setConfirmDiscard(false);
              onClose();
            }}
          />
        )}

        <div className="flex-1 min-h-0 overflow-y-auto px-5 sm:px-6 py-4 space-y-4">
          {children}
        </div>

        {footer && (
          <footer className="flex flex-wrap items-center justify-end gap-2.5 border-t border-[#303D52] px-5 sm:px-6 py-4 shrink-0 bg-[#151D2E]">
            {typeof footer === "function" ? footer({ requestClose: attemptClose }) : footer}
          </footer>
        )}
      </div>
    </div>,
    document.body,
  );
}

export function ViewportDrawer({
  isOpen = true,
  title,
  subtitle,
  icon,
  ariaLabel,
  onClose,
  closeLabel = "Close drawer",
  widthClass = "sm:max-w-xl lg:max-w-2xl",
  hasUnsavedChanges = false,
  closeOnBackdrop = true,
  returnFocusTo,
  headerExtra,
  footer,
  children,
}: {
  isOpen?: boolean;
  title: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  ariaLabel?: string;
  onClose: () => void;
  closeLabel?: string;
  widthClass?: string;
  hasUnsavedChanges?: boolean;
  closeOnBackdrop?: boolean;
  returnFocusTo?: HTMLElement | null;
  headerExtra?: ReactNode;
  footer?: ReactNode | ((ctx: { requestClose: () => void }) => ReactNode);
  children: ReactNode;
}) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  const titleId = useId();
  const [confirmDiscard, setConfirmDiscard] = useState(false);

  const attemptClose = useCallback(() => {
    if (hasUnsavedChanges) {
      setConfirmDiscard(true);
      return;
    }
    setConfirmDiscard(false);
    onClose();
  }, [hasUnsavedChanges, onClose]);

  useEffect(() => {
    if (!hasUnsavedChanges) {
      setConfirmDiscard(false);
    }
  }, [hasUnsavedChanges]);

  useOverlayBehavior({
    isOpen,
    onAttemptClose: attemptClose,
    panelRef,
    returnFocusTo,
  });

  if (!isOpen || typeof document === "undefined") return null;

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={ariaLabel}
      aria-labelledby={ariaLabel ? undefined : titleId}
      className="fixed inset-0 z-50 flex justify-end bg-[#0D101B]/75 backdrop-blur-sm"
      onMouseDown={(e) => {
        if (closeOnBackdrop && e.target === e.currentTarget) {
          attemptClose();
        }
      }}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className={`w-full ${widthClass} h-full max-h-dvh flex flex-col bg-[#151D2E] border-l border-[#303D52] shadow-2xl focus:outline-none`}
      >
        <header className="flex items-start justify-between gap-3 border-b border-[#303D52] px-5 sm:px-6 py-4 shrink-0 bg-[#101625]">
          <div className="flex items-start gap-2.5 min-w-0">
            {icon && <span className="shrink-0 mt-0.5">{icon}</span>}
            <div className="min-w-0">
              <h2 id={titleId} className="np-section-title break-words">
                {title}
              </h2>
              {subtitle && (
                <div className="text-[13px] text-[#B8C4D6] mt-1">{subtitle}</div>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {headerExtra}
            <button
              type="button"
              onClick={attemptClose}
              className="p-2 hover:bg-[#202C42] rounded-lg text-[#B8C4D6] hover:text-[#F1F5F9] transition-colors"
              aria-label={closeLabel}
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </header>

        {confirmDiscard && (
          <UnsavedChangesPrompt
            onKeepEditing={() => setConfirmDiscard(false)}
            onDiscard={() => {
              setConfirmDiscard(false);
              onClose();
            }}
          />
        )}

        <div className="flex-1 min-h-0 overflow-y-auto px-5 sm:px-6 py-5 space-y-5">
          {children}
        </div>

        {footer && (
          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-[#303D52] px-5 sm:px-6 py-4 shrink-0 bg-[#101625]">
            {typeof footer === "function" ? footer({ requestClose: attemptClose }) : footer}
          </footer>
        )}
      </div>
    </div>,
    document.body,
  );
}
