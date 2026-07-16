import { useEffect } from "react";

export default function usePanelKeyboardShortcuts({
  panelRef,
  selectedField,
  locateNext,
  locatePrev,
  triggerManualSave,
}) {
  useEffect(() => {
    const getAllFocusableFields = () => {
      if (!panelRef.current) return [];
      return Array.from(panelRef.current.querySelectorAll("textarea[data-field-id]"));
    };

    const focusNextField = () => {
      const fields = getAllFocusableFields();
      const active = document.activeElement;
      const index = fields.findIndex((el) => el === active);

      if (index >= 0 && index < fields.length - 1) {
        fields[index + 1].focus();
        return;
      }

      if (index === -1 && fields.length) {
        fields[0].focus();
      }
    };

    const focusPrevField = () => {
      const fields = getAllFocusableFields();
      const active = document.activeElement;
      const index = fields.findIndex((el) => el === active);

      if (index > 0) {
        fields[index - 1].focus();
        return;
      }

      if (index === -1 && fields.length) {
        fields[fields.length - 1].focus();
      }
    };

    const blurActiveField = () => {
      const active = document.activeElement;
      if (active && panelRef.current?.contains(active)) {
        active.blur();
      }
    };

    const lower = (s) => String(s || "").toLowerCase();

    const handleKeyDown = (e) => {
      const active = document.activeElement;
      const isTextInput =
        active &&
        (active.tagName === "INPUT" || active.tagName === "TEXTAREA" || active.isContentEditable);

      const isInsidePanel = active ? panelRef.current?.contains(active) : false;

      if ((e.metaKey || e.ctrlKey) && lower(e.key) === "s") {
        e.preventDefault();
        triggerManualSave?.();
        return;
      }

      if (e.key === "Escape") {
        if (isInsidePanel) {
          e.preventDefault();
          blurActiveField();
        }
        return;
      }

      if (e.key === "Tab") {
        if (!isInsidePanel) return;
        e.preventDefault();
        if (e.shiftKey) {
          focusPrevField();
        } else {
          focusNextField();
        }
        return;
      }

      if (e.key === "Enter") {
        if (isTextInput) return;
        if (!selectedField?.value) return;

        e.preventDefault();
        if (e.shiftKey) {
          locatePrev?.();
        } else {
          locateNext?.();
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [panelRef, selectedField, locateNext, locatePrev, triggerManualSave]);
}