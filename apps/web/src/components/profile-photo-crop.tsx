"use client";

import { useEffect, useRef, useState, type PointerEvent } from "react";
import { Check, Crop, X } from "lucide-react";

const SIZE = 512;
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

export function ProfilePhotoCrop({ file, title, onCancel, onApply }: {
  file: File;
  title: string;
  onCancel: () => void;
  onApply: (cropped: File) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const [image, setImage] = useState<ImageBitmap | null>(null);
  const [zoom, setZoom] = useState(100);
  const [horizontal, setHorizontal] = useState(50);
  const [vertical, setVertical] = useState(50);
  const [error, setError] = useState("");
  const [applying, setApplying] = useState(false);

  useEffect(() => {
    const modal = dialog.current;
    if (!modal) return;
    modal.showModal();
    return () => modal.close();
  }, []);

  useEffect(() => {
    let cancelled = false;
    let bitmap: ImageBitmap | undefined;
    createImageBitmap(file).then((decoded) => {
      bitmap = decoded;
      if (cancelled) { decoded.close(); return; }
      if (decoded.width * decoded.height > 16_000_000) {
        decoded.close();
        setError("Choose an image no larger than 16 megapixels.");
        return;
      }
      setImage(decoded);
    }).catch(() => { if (!cancelled) setError("This image couldn’t be opened. Try a JPEG, PNG or WebP."); });
    return () => { cancelled = true; bitmap?.close(); };
  }, [file]);

  useEffect(() => {
    const context = canvas.current?.getContext("2d");
    if (!image || !context) return;
    const edge = Math.min(image.width, image.height) * 100 / zoom;
    const x = (image.width - edge) * horizontal / 100;
    const y = (image.height - edge) * vertical / 100;
    context.fillStyle = "#fff";
    context.fillRect(0, 0, SIZE, SIZE);
    context.drawImage(image, x, y, edge, edge, 0, 0, SIZE, SIZE);
  }, [image, zoom, horizontal, vertical]);

  function apply() {
    if (!image || !canvas.current || applying) return;
    setApplying(true);
    canvas.current.toBlob((blob) => {
      if (!blob) {
        setError("The crop couldn’t be saved. Try another image.");
        setApplying(false);
        return;
      }
      const name = file.name.replace(/\.[^.]+$/, "") || "profile-photo";
      onApply(new File([blob], `${name}-crop.jpg`, { type: "image/jpeg" }));
    }, "image/jpeg", 0.9);
  }

  function moveCrop(event: PointerEvent<HTMLCanvasElement>) {
    const positions = pointers.current;
    const previous = positions.get(event.pointerId);
    if (!previous || !image) return;
    const current = { x: event.clientX, y: event.clientY };
    const other = [...positions].find(([id]) => id !== event.pointerId)?.[1];
    positions.set(event.pointerId, current);
    if (other) {
      const oldDistance = Math.hypot(previous.x - other.x, previous.y - other.y);
      if (oldDistance > 0) {
        const ratio = Math.hypot(current.x - other.x, current.y - other.y) / oldDistance;
        setZoom((value) => clamp(value * ratio, 100, 300));
      }
      return;
    }
    const edge = Math.min(image.width, image.height) * 100 / zoom;
    const width = event.currentTarget.getBoundingClientRect().width || 1;
    const move = (value: number, pixels: number, distance: number) =>
      distance > 0 ? clamp(value - pixels * edge * 100 / (width * distance), 0, 100) : value;
    setHorizontal((value) => move(value, current.x - previous.x, image.width - edge));
    setVertical((value) => move(value, current.y - previous.y, image.height - edge));
  }

  return <dialog ref={dialog} className="onboarding-crop-dialog" aria-labelledby="photo-crop-title" onCancel={(event) => {
    event.preventDefault();
    if (!applying) onCancel();
  }}>
    <section className="onboarding-crop">
    <header className="onboarding-crop-header">
      <h3 id="photo-crop-title"><Crop size={19} aria-hidden /> {title}</h3>
      <button type="button" className="onboarding-crop-close" aria-label="Close crop editor" onClick={onCancel} disabled={applying}><X size={20} aria-hidden /></button>
    </header>
    {error ? <p className="field-error" role="alert">{error}</p> : <>
      <p className="onboarding-guide">Drag to position the photo. Pinch or use the slider to zoom. The square preview is what gets saved.</p>
      <canvas ref={canvas} width={SIZE} height={SIZE} aria-label="Square crop preview" hidden={!image}
        onPointerDown={(event) => {
          if (pointers.current.size >= 2 || event.button !== 0) return;
          pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={moveCrop}
        onPointerUp={(event) => { pointers.current.delete(event.pointerId); }}
        onPointerCancel={(event) => { pointers.current.delete(event.pointerId); }}
        onLostPointerCapture={(event) => { pointers.current.delete(event.pointerId); }} />
      {!image && <p role="status">Opening your photo…</p>}
      {image && <div className="onboarding-crop-controls">
        <label>Zoom<input type="range" min={100} max={300} value={zoom} onChange={(event) => setZoom(event.target.valueAsNumber)} /></label>
        <label>Left to right<input type="range" min={0} max={100} value={horizontal} onChange={(event) => setHorizontal(event.target.valueAsNumber)} /></label>
        <label>Top to bottom<input type="range" min={0} max={100} value={vertical} onChange={(event) => setVertical(event.target.valueAsNumber)} /></label>
      </div>}
    </>}
    <div className="onboarding-detail-row">
      <button type="button" className="button button-secondary" onClick={onCancel} disabled={applying}>Cancel crop</button>
      <button type="button" className="button button-primary" disabled={applying || !image || !!error} onClick={apply}><Check size={16} aria-hidden /> {applying ? "Applying…" : "Use this crop"}</button>
    </div>
    </section>
  </dialog>;
}
