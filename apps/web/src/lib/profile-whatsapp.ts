/** Use only a published number or the opt-in wa.me destination supplied by the video feed. */
export function profileWhatsApp(destination: string, publicName: string) {
  const digits = destination.replace(/^(?:https:\/\/wa\.me\/|\+)/, "");
  if (!/^[1-9]\d{6,14}$/.test(digits)) return undefined;
  const message = `Hi ${publicName.trim()}, I saw your profile on City Escort Finder - cityescortfinder.com`;
  return `https://wa.me/${digits}?text=${encodeURIComponent(message)}`;
}
