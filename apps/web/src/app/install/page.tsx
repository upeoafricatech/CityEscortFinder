import type { Metadata } from "next";
import { InstallButton } from "@/components/pwa";

export const metadata: Metadata = { title: "Install app" };

export default function Install() {
  return (
    <section className="wrap page content-page">
      <div className="page-heading"><h1>Install the app</h1><p>Add the directory to your device for quick access.</p></div>
      <section className="panel"><h2>Android and desktop</h2><p>In a compatible browser, open the browser menu and choose Install app or Add to home screen.</p><InstallButton /></section>
      <section className="panel"><h2>iPhone and iPad</h2><p>Open this site in Safari, tap Share, then choose Add to Home Screen.</p></section>
      <section className="panel"><h2>Offline use</h2><p>The app shows an offline page when you lose your connection. Browsing profiles or opening your account requires internet access.</p></section>
    </section>
  );
}
