import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { Icon, type IconName } from "../ui/Icon";

interface Action {
  label: string;
  icon: IconName;
  // a quiet note on the right, like a count
  note?: string;
  // the current choice in a pick-one menu (shown with a check)
  selected?: boolean;
  run?: () => void;
  children?: Action[];
  danger?: boolean;
  disabled?: boolean;
}

export function SidebarActionMenu({ label, disabled, actions, icon = "dots", active = false, triggerText, triggerClassName }: {
  label: string; disabled: boolean; actions: Action[];
  // the trigger's icon, and whether it shows as switched on (a filter in use, say)
  icon?: IconName; active?: boolean;
  triggerText?: string;
  triggerClassName?: string;
}) {
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [branch, setBranch] = useState<string | null>(null);
  const focusChild = useRef(false);
  const branchButton = useRef<HTMLButtonElement>(null);
  const submenu = useRef<HTMLDivElement>(null);

  function close(restore = true) {
    setOpen(false);
    setBranch(null);
    if (restore) trigger.current?.focus();
  }

  useLayoutEffect(() => {
    if (!open || !panel.current || !trigger.current) return;
    const box = trigger.current.getBoundingClientRect();
    const menu = panel.current;
    menu.style.left = Math.max(8, Math.min(box.left, window.innerWidth - menu.offsetWidth - 8)) + "px";
    menu.style.top = Math.max(8, Math.min(box.bottom + 4, window.innerHeight - menu.offsetHeight - 8)) + "px";
    menu.querySelector<HTMLButtonElement>("button:enabled")?.focus();
  }, [open]);

  useLayoutEffect(() => {
    const sub = submenu.current;
    const parent = branchButton.current;
    if (!branch || !sub || !parent || !panel.current) return;
    const box = panel.current.getBoundingClientRect();
    const width = sub.offsetWidth;
    const rightFits = box.right + width <= window.innerWidth - 8;
    const leftFits = box.left - width >= 8;
    sub.style.left = (rightFits ? box.right : leftFits ? box.left - width : box.left) + "px";
    const top = rightFits || leftFits ? parent.getBoundingClientRect().top : box.bottom;
    sub.style.top = Math.max(8, Math.min(top, window.innerHeight - sub.offsetHeight - 8)) + "px";
    if (focusChild.current) {
      sub.querySelector<HTMLButtonElement>("button:enabled")?.focus();
      focusChild.current = false;
    }
  }, [branch]);

  useEffect(() => {
    if (!open) return;
    function outside(event: Event) {
      if (event.target instanceof Node && !panel.current?.contains(event.target) &&
          !trigger.current?.contains(event.target)) close(false);
    }
    function resize() { close(false); }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    window.addEventListener("resize", resize);
    window.addEventListener("scroll", outside, true);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
      window.removeEventListener("resize", resize);
      window.removeEventListener("scroll", outside, true);
    };
  }, [open]);

  function keys(event: KeyboardEvent<HTMLDivElement>) {
    const button = event.target as HTMLButtonElement;
    const group = button.closest('[role="menu"]');
    const items = Array.from(group?.querySelectorAll<HTMLButtonElement>(":scope > button:enabled") ?? []);
    const index = items.indexOf(button);
    if (event.key === "Escape" || (event.key === "ArrowLeft" && branch)) {
      if (branch) { setBranch(null); branchButton.current?.focus(); } else close();
    } else if (event.key === "ArrowRight" && button === branchButton.current) {
      button.click();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      items[(index + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus();
    } else if (event.key === "Tab") {
      close();
      return;
    } else return;
    event.preventDefault();
    event.stopPropagation();
  }

  function entry(action: Action) {
    return <button key={action.label} type="button" role="menuitem" disabled={action.disabled}
      ref={action.children ? branchButton : undefined} aria-haspopup={action.children ? "menu" : undefined}
      aria-expanded={action.children ? branch === action.label : undefined}
      className={action.danger ? "menu-danger" : action.selected ? "menu-selected" : undefined}
      aria-current={action.selected ? "true" : undefined}
      onMouseEnter={() => { if (!submenu.current?.contains(document.activeElement)) setBranch(action.children ? action.label : null); }}
      onClick={() => {
        if (action.children) {
          if (branch === action.label) submenu.current?.querySelector<HTMLButtonElement>("button:enabled")?.focus();
          else { focusChild.current = true; setBranch(action.label); }
        } else { close(); action.run?.(); }
      }}>
      <Icon name={action.icon} /><span>{action.label}</span>
      {action.note && <small className="menu-note">{action.note}</small>}
      {action.selected && <Icon name="check" />}
      {action.children && <Icon name="chevron" />}
    </button>;
  }
  const children = actions.find(action => action.label === branch)?.children;
  return <>
    <button ref={trigger} type="button" className={triggerClassName ?? `sidebar-more-actions${active ? " is-active" : ""}`} aria-label={label}
      aria-haspopup="menu" aria-expanded={open} disabled={disabled}
      onClick={() => { if (open) close(); else setOpen(true); }}><Icon name={icon} />{triggerText && <><span>{triggerText}</span><Icon name="chevron" /></>}</button>
    {open && createPortal(<div className="sidebar-action-popover" ref={panel} onKeyDown={keys}>
      <div role="menu" aria-label={label}>{actions.map(entry)}</div>
      {children && <div role="menu" ref={submenu} aria-label={branch ?? undefined}
        className="sidebar-project-picker">{children.map(action => <button type="button" key={action.label + children.indexOf(action)}
          role="menuitem" disabled={action.disabled} onClick={() => { close(); action.run?.(); }}>
          <Icon name={action.icon} /><span>{action.label}</span>
        </button>)}</div>}
    </div>, document.body)}
  </>;
}
