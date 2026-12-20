import { useEffect, useRef, useState } from "react";
import { Image, Images, Upload, Video as VideoIcon } from "lucide-react";
import { checkAccount, errorMessage, request, write, type Session } from "@/lib/api";
import { ProfilePhotoCrop } from "./profile-photo-crop";

type Photo = { replaces?: string | null; id: string; kind: "main" | "portfolio"; status: string };
type Video = { replaces?: string | null; id: string; title: string; status: string };
const uploadTypes = [
  { kind: "main", label: "Main profile photo", action: "Choose main image", hint: "JPEG, PNG or WebP, up to 2 MB. Adjust the square crop before uploading.", limit: 1, Icon: Image },
  { kind: "portfolio", label: "Portfolio photos", action: "Choose photos", hint: "Up to 10 photos, 2 MB each. Crop each photo before it uploads.", limit: 10, Icon: Images },
  { kind: "video", label: "Introduction videos", action: "Choose videos", hint: "Up to 3 MP4 clips, 30 seconds and 8 MB each.", limit: 3, Icon: VideoIcon },
] as const;
type MediaKind = typeof uploadTypes[number]["kind"];

export function OnboardingMedia({ rosterEntryId, localPreview = false, accountEmail, details, confirmed, onBusyChange }: {
  accountEmail: string;
  rosterEntryId?: number;
  localPreview?: boolean;
  details: { photo_uploads_enabled: boolean; video_uploads_enabled: boolean; age_verified_at: boolean | string | null; identity_verified_at: boolean | string | null };
  confirmed: boolean;
  onBusyChange: (busy: boolean) => void;
}) {
  const base = rosterEntryId ? `agency-workspace/${rosterEntryId}` : "profile/me";
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [videos, setVideos] = useState<Video[]>([]);
  const [ready, setReady] = useState({ photos: false, videos: false });
  const [loadFailed, setLoadFailed] = useState(false);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [consent, setConsent] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [crop, setCrop] = useState<{ kind: "main" | "portfolio"; files: File[]; index: number; replaces?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const inputs = useRef<Partial<Record<MediaKind, HTMLInputElement | null>>>({});
  const photosEnabled = details.photo_uploads_enabled;
  const videosEnabled = details.video_uploads_enabled;
  const videoPermitted = confirmed && (localPreview || (!!details.age_verified_at && !!details.identity_verified_at));

  useEffect(() => {
    const controller = new AbortController();
    Promise.allSettled([
      request<Photo[]>(`${base}/photos/`, { signal: controller.signal }),
      request<Video[]>(`${base}/videos/`, { signal: controller.signal }),
    ]).then(([images, clips]) => {
      if (controller.signal.aborted) return;
      if (images.status === "fulfilled") setPhotos(images.value);
      if (clips.status === "fulfilled") setVideos(clips.value);
      setReady({ photos: images.status === "fulfilled", videos: clips.status === "fulfilled" });
      setLoadFailed(images.status === "rejected" || clips.status === "rejected");
    });
    return () => controller.abort();
  }, [base, loadAttempt]);

  function canSelect(kind: MediaKind) {
    const permitted = kind === "video" ? videoPermitted : confirmed;
    const loaded = kind === "video" ? ready.videos : ready.photos;
    return (kind === "video" ? videosEnabled : photosEnabled) && permitted && loaded;
  }

  function openPicker(kind: MediaKind) {
    if (!consent) {
      setError("Check the media consent box before choosing files.");
      return;
    }
    inputs.current[kind]?.click();
  }

  function selectFiles(kind: MediaKind, selected: File[], remaining: number, replaces?: string) {
    if (!selected.length || busy || crop || !consent || !canSelect(kind)) return;
    setError("");
    setMessage("");
    const input = inputs.current[kind];
    if (input) input.value = "";
    if (selected.length > remaining) { setError(`Choose up to ${remaining} file(s) in this section.`); return; }
    const maxBytes = (kind === "video" ? 8 : 2) * 1024 * 1024;
    if (selected.some((file) => file.size === 0 || file.size > maxBytes)) {
      setError(kind === "video" ? "Choose MP4 videos no larger than 8 MB each." : "Choose photos no larger than 2 MB each.");
      return;
    }
    if (selected.some((file) => kind === "video"
      ? !/\.mp4$/i.test(file.name)
      : !/\.(jpe?g|png|webp)$/i.test(file.name))) {
      setError(kind === "video" ? "Choose MP4 videos." : "Choose JPEG, PNG or WebP photos.");
      return;
    }
    if (kind === "video") upload(kind, selected, undefined, replaces);
    else setCrop({ kind, files: selected, index: 0, replaces });
  }

  async function perform(action: () => Promise<void>) {
    setBusy(true);
    onBusyChange(true);
    setMessage("");
    setError("");
    try { await action(); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); onBusyChange(false); }
  }

  function upload(kind: MediaKind, selected: File[], onUploaded?: () => void, replaces?: string) {
    void perform(async () => {
      const session = await request<Session>("auth/session/");
      checkAccount(session, accountEmail);
      for (const file of selected) {
        const data = new FormData();
        data.set("consent", "true");
        if (replaces) data.set("replaces", replaces);
        const options = { method: "POST", body: data, headers: { "X-CSRFToken": session.csrf_token } };
        if (kind === "video") {
          data.set("title", file.name.replace(/\.[^.]+$/, "").trim().slice(0, 80) || "Introduction");
          data.set("video", file);
          const clip = await request<Video>(`${base}/videos/`, options);
          setVideos((current) => [...current, clip]);
        } else {
          data.set("kind", kind);
          data.set("photo", file);
          const photo = await request<Photo>(`${base}/photos/`, options);
          setPhotos((current) => [...current, photo]);
        }
      }
      const input = inputs.current[kind];
      if (input) input.value = "";
      setMessage(rosterEntryId ? "Upload saved for staff review." : kind === "video" ? "Video saved to your listing." : "Photo saved to your listing.");
      onUploaded?.();
    });
  }

  return <section className="onboarding-detail-group">
    {(!photosEnabled || !videosEnabled) && <p className="onboarding-guide" role="status">
      {!photosEnabled && !videosEnabled ? "New media uploads are paused." :
        !photosEnabled ? "Photo uploads are paused." : "Video uploads are paused."}
    </p>}
    {(photosEnabled || videosEnabled) && !confirmed && <p className="onboarding-guide">Confirm your email to upload media.</p>}
    {videosEnabled && confirmed && !videoPermitted && <p className="onboarding-guide">
      {rosterEntryId ? "Videos unlock when staff verify this person’s age and identity." : "Videos require age and identity verification."}
    </p>}
    {loadFailed && <div className="onboarding-detail-row">
      <p>Some saved media couldn’t load.</p>
      <button type="button" className="plain-button" disabled={busy} onClick={() => { setLoadFailed(false); setLoadAttempt((count) => count + 1); }}>Retry loading media</button>
    </div>}
    {(photosEnabled || (videosEnabled && videoPermitted)) && confirmed && <label className="checkbox-label"><input type="checkbox" checked={consent} disabled={busy} onChange={(event) => setConsent(event.target.checked)} /><span>{localPreview ? "I have permission to use these test files locally. They contain no real people." : rosterEntryId ? "Only this adult appears in these files. They’ve agreed to publication after review." : "I appear alone and consent to publication after review."}</span></label>}
    {uploadTypes.map(({ kind, label, action, hint, limit, Icon }) => {
      const items = kind === "video" ? videos : photos.filter((photo) => photo.kind === kind);
      const enabled = kind === "video" ? videosEnabled : photosEnabled;
      if (!enabled && !items.length) return null;
      const remaining = limit - items.filter(item => !item.replaces).length;
      return <div className="onboarding-media-field" key={kind}>
        <h2>{label}</h2>
        {enabled && remaining > 0 && <><button type="button" className="onboarding-upload-card" disabled={busy || !canSelect(kind)} aria-label={action}
          onClick={() => openPicker(kind)}>
          <Icon size={22} aria-hidden />
          <span><strong>{action}</strong><small className="onboarding-guide">{hint}</small></span>
          <Upload className="onboarding-upload-action" size={19} aria-hidden />
        </button>
          <input hidden aria-label={action} ref={(input) => { inputs.current[kind] = input; }} type="file" disabled={busy || !canSelect(kind)} multiple={kind !== "main"}
            accept={kind === "video" ? "video/mp4,.mp4" : "image/jpeg,image/png,image/webp"}
            onChange={(event) => selectFiles(kind, [...(event.target.files ?? [])], remaining)} />
        </>}
        {enabled && crop?.kind === kind && <ProfilePhotoCrop
          key={crop.index}
          file={crop.files[crop.index]}
          title={kind === "main" ? "Crop main image" : `Crop portfolio photo ${crop.index + 1} of ${crop.files.length}`}
          onCancel={() => setCrop(null)}
          onApply={(photo) => {
            const next = crop.index + 1;
            setCrop(null);
            upload(kind, [photo], () => {
              if (next < crop.files.length) setCrop({ ...crop, index: next });
            }, crop.replaces);
          }}
        />}
        {items.length > 0 && <ul className="onboarding-selected-details">{items.map((item, index) => <li key={item.id}>
          {"kind" in item && item.status !== "rejected" && (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={`/api/v1/${base}/photos/${item.id}/`} alt={`${label} ${index + 1}`}
              width={64} height={64} loading="lazy" style={{ objectFit: "cover", borderRadius: 6 }} />
          )}
          {rosterEntryId && "title" in item && item.status !== "rejected" && <video controls playsInline preload="none"
            aria-label={`Introduction video ${index + 1}`} src={`/api/v1/${base}/videos/${item.id}/`} />}
          {"title" in item ? item.title : `Photo ${index + 1}`} · {item.status === "pending" ? "Pending review" : item.status}
          {item.replaces && <small>Replacement</small>}
          {localPreview && enabled && item.status === "approved" && !items.some(other => other.replaces === item.id) &&
            <label className="local-media-replace">Replace
              <input type="file" aria-label={"Replace " + label + " " + (index+1)}
                accept={kind === "video" ? "video/mp4,.mp4" : "image/jpeg,image/png,image/webp"}
                disabled={busy || !!crop || !canSelect(kind) || !consent}
                onChange={event => {
                  selectFiles(kind, [...(event.target.files ?? [])], 1, item.id);
                  event.target.value = "";
                }} />
            </label>}
          <button type="button" disabled={busy || items.some(other => other.replaces === item.id)} onClick={() => void perform(async () => {
            await write(`${base}/${kind === "video" ? "videos" : "photos"}/${item.id}/`, {}, "DELETE", accountEmail);
            if (kind === "video") setVideos((current) => current.filter((clip) => clip.id !== item.id));
            else setPhotos((current) => current.filter((photo) => photo.id !== item.id));
            setMessage("Media removed.");
          })}>Remove</button>
        </li>)}</ul>}
      </div>;
    })}
    {busy && <p role="status">Saving media…</p>}
    {message && <p role="status">{message}</p>}
    {error && <p className="field-error" role="alert">{error}</p>}
  </section>;
}
