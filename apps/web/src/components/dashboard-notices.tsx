"use client";

import { WhatsAppIcon } from "./whatsapp-icon";
import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, ArrowUpRight, Bell, Check, Clock3, Megaphone, Receipt } from "lucide-react";
import { request, write } from "@/lib/api";

type Notice = {
  id: number;
  kind: "announcement" | "renewal" | "payment";
  title: string;
  message: string;
  link: string;
  link_label: string;
  support?: string;
  whatsapp?: string;
  created_at: string;
  read: boolean;
};
type Inbox = { results: Notice[]; unread: number; has_more: boolean };
const inboxChanged = "dashboard-inbox-changed";
const noticeDate = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "Africa/Nairobi" });
const pageSize = 12;

function useInbox(limit: number, offset: number) {
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let controller: AbortController | undefined;
    function refresh() {
      if (document.hidden) return;
      controller?.abort();
      const requestController = new AbortController();
      controller = requestController;
      request<Inbox>(`notifications/?limit=${limit}&offset=${offset}`, { signal: requestController.signal }).then(
        (data) => {
          if (requestController.signal.aborted) return;
          setInbox(data);
          setFailed(false);
        },
        () => { if (!requestController.signal.aborted) setFailed(true); },
      );
    }
    refresh();
    const timer = window.setInterval(refresh, 30_000);
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("online", refresh);
    window.addEventListener(inboxChanged, refresh);
    return () => {
      controller?.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("online", refresh);
      window.removeEventListener(inboxChanged, refresh);
    };
  }, [limit, offset, retry]);

  return {
    inbox, failed,
    retryLoad() { setFailed(false); setRetry((value) => value + 1); },
    reset() { setInbox(null); setFailed(false); },
  };
}

function NoticeList({ accountEmail, inbox, failed, retryLoad }: Pick<ReturnType<typeof useInbox>, "inbox" | "failed" | "retryLoad"> & { accountEmail: string }) {
  if (!inbox && failed) return <div className="dashboard-notices-empty">
    <p role="alert">Notifications couldn’t load.</p>
    <button type="button" className="button button-secondary" onClick={retryLoad}>Try again</button>
  </div>;
  if (!inbox) return <p className="dashboard-notices-empty" role="status">Loading notifications…</p>;
  if (!inbox.results?.length) return <p className="dashboard-notices-empty">You don’t have any notifications yet.</p>;
  return <ul className="dashboard-notice-list">{inbox.results.map((notice) => (
    <NoticeRow key={`${notice.kind}-${notice.id}`} notice={notice} accountEmail={accountEmail} />
  ))}</ul>;
}

function NoticeRow({ notice, accountEmail }: { notice: Notice; accountEmail: string }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);
  const Icon = notice.kind === "payment" ? Receipt : notice.kind === "renewal" ? Clock3 : Megaphone;

  async function markRead() {
    setPending(true);
    setError(false);
    try {
      await write(`notifications/${notice.kind}/${notice.id}/read/`, {}, "POST", accountEmail);
      window.dispatchEvent(new Event(inboxChanged));
    } catch {
      setError(true);
    } finally {
      setPending(false);
    }
  }

  return <li data-unread={!notice.read}>
    <span className="dashboard-notice-icon"><Icon size={17} aria-hidden /></span>
    <div>
      <div className="dashboard-notice-meta">
        <time dateTime={notice.created_at}>{noticeDate.format(new Date(notice.created_at))}</time>
        {!notice.read && <span className="dashboard-notice-unread">Unread</span>}
      </div>
      <strong>{notice.title}</strong>
      <p>{notice.message}</p>
      <div className="dashboard-notice-actions">
        {notice.link && <Link href={notice.link} className="text-link">{notice.link_label || "Open"} <ArrowUpRight size={14} aria-hidden /></Link>}
        {notice.support && <Link className="text-link" href="/contact">Contact support</Link>}
        {notice.whatsapp && <a className="text-link" href={notice.whatsapp} rel="noreferrer"><WhatsAppIcon /> WhatsApp</a>}
        {!notice.read && <button className="dashboard-notice-read" type="button" onClick={() => void markRead()} disabled={pending}>
          <Check size={15} aria-hidden /> {pending ? "Saving…" : "Mark as read"}
        </button>}
      </div>
      {error && <p className="field-error" role="alert">Couldn’t mark this notification as read. Try again.</p>}
    </div>
  </li>;
}

export function DashboardNotices({ accountEmail }: { accountEmail: string }) {
  const data = useInbox(3, 0);
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const panelId = useId();
  const unread = data.inbox?.unread ?? 0;

  useEffect(() => {
    if (!open) return;
    function onPointer(event: PointerEvent) {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpen(false);
      trigger.current?.focus();
    }
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="dashboard-notices" ref={root}>
      <button ref={trigger} type="button" className="theme-switch dashboard-notices-button"
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"} aria-expanded={open} aria-controls={open ? panelId : undefined}
        onClick={() => setOpen((value) => !value)}>
        <Bell size={19} aria-hidden />
        {unread > 0 && <span className="dashboard-notices-count" aria-hidden>{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && <div className="dashboard-notices-panel" id={panelId} role="region" aria-label="Latest notifications">
        <p className="dashboard-notices-title">Notifications</p>
        <NoticeList {...data} accountEmail={accountEmail} />
        <Link className="dashboard-notices-all text-link" href="/dashboard?view=notifications" onClick={() => setOpen(false)}>
          View all notifications <ArrowRight size={16} aria-hidden />
        </Link>
      </div>}
    </div>
  );
}

function DeviceAlerts({ email }: { email: string }) {
  const [key, setKey] = useState("");
  const [retry, setRetry] = useState(0);
  const [setupFailed, setSetupFailed] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!("serviceWorker" in navigator && "PushManager" in window)) return;
    const abort = new AbortController();
    void request<{ key: string }>("notifications/device/", { signal: abort.signal }).then(async data => {
      const registration = await navigator.serviceWorker.ready;
      if (abort.signal.aborted || new URL(registration.scope).pathname !== "/") return;
      const sub = await registration.pushManager.getSubscription();
      const saved = sub && await write<{ enabled: boolean }>("notifications/device/",
        { endpoint: sub.endpoint, enabled: false, check: true }, "POST", email);
      if (abort.signal.aborted) return;
      setEnabled(Boolean(saved?.enabled));
      setKey(data.key);
      setSetupFailed(false);
    }).catch(() => { if (!abort.signal.aborted) setSetupFailed(true); });
    return () => abort.abort();
  }, [email, retry]);
  async function toggle() {
    setBusy(true);
    setError("");
    try {
      const permission = enabled ? "granted" : await Notification.requestPermission();
      if (permission !== "granted") {
        setError("Device alerts are off. Messages are still available in this inbox.");
        return;
      }
      const registration = await navigator.serviceWorker.ready;
      if (new URL(registration.scope).pathname !== "/") throw new Error();
      const previous = await registration.pushManager.getSubscription();
      if (enabled && !previous) { setEnabled(false); return; }
      const subscription = previous ?? await registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
      try {
        await write("notifications/device/", { endpoint: subscription.endpoint, enabled: !enabled }, "POST", email);
      } catch (failure) {
        if (!previous) await subscription.unsubscribe();
        throw failure;
      }
      setEnabled(!enabled);
      if (enabled) await subscription.unsubscribe();
    } catch { setError("Alerts couldn’t be updated. Check your connection and permissions, then try again."); }
    finally { setBusy(false); }
  }
  if (setupFailed) return <p role="alert">Device settings couldn’t load.{" "}
    <button className="button button-secondary" onClick={() => setRetry(value => value + 1)}>Retry</button></p>;
  if (!key && !enabled) return null;
  return <div><button className="button button-secondary" disabled={busy} onClick={toggle}>
    {enabled ? "Turn off payment alerts" : "Allow payment alerts on this device"}
  </button>{error && <p role="alert">{error}</p>}</div>;
}

export function DashboardInboxPage({ accountEmail }: { accountEmail: string }) {
  const [offset, setOffset] = useState(0);
  const data = useInbox(pageSize, offset);
  const lastStart = offset > 0 ? offset - pageSize : 0;

  function changePage(next: number) {
    data.reset();
    setOffset(next);
  }

  return <section className="dashboard-inbox" aria-labelledby="dashboard-inbox-title">
    <h2 className="workspace-section-title" id="dashboard-inbox-title" tabIndex={-1} data-page-title="">Notifications</h2>
    <DeviceAlerts email={accountEmail} />
    <div className="panel">
      <NoticeList {...data} accountEmail={accountEmail} />
      {(offset > 0 || data.inbox?.has_more) && <nav className="billing-pagination" aria-label="Notification pages">
        <button className="button button-secondary" type="button" disabled={!offset} onClick={() => changePage(lastStart)}><ArrowLeft size={16} aria-hidden /> Previous</button>
        <button className="button button-secondary" type="button" disabled={!data.inbox?.has_more} onClick={() => changePage(offset + pageSize)}>Next <ArrowRight size={16} aria-hidden /></button>
      </nav>}
    </div>
  </section>;
}
