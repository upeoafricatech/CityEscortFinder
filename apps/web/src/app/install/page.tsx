import type { Metadata } from "next";
import Image from "next/image";
import { Monitor, Share, Smartphone, WifiOff } from "lucide-react";
import { HelpItem, HelpPage } from "@/components/help-page";
import { InstallButton } from "@/components/pwa";
import { readSiteBrand } from "@/lib/public-api";

export const metadata: Metadata = { title: "Install app", alternates: { canonical: "/install" } };

export default async function Install() {
  const brand = await readSiteBrand();
  return <HelpPage title="Install the app" view="install"
    intro="Open the directory from your home screen or desktop. The app name and icon will be visible on this device.">
    <div className="help-article">
      <div className="help-app">
        <Image src={brand.appIcon || brand.icon} alt="" width={72} height={72} unoptimized />
        <div><h2>{brand.name}</h2><p>Install directly from your browser.</p><InstallButton /></div>
      </div>
      <HelpItem icon={Smartphone} title="Android">
        <p>Open this page in Chrome. Tap the three dots, choose <strong>Add to Home screen</strong>, then <strong>Install</strong>. Follow the prompt to confirm.</p>
      </HelpItem>
      <HelpItem icon={Share} title="iPhone and iPad">
        <p>In Safari, open <strong>Share</strong> and choose <strong>Add to Home Screen</strong>. Turn on <strong>Open as Web App</strong> if offered, then tap <strong>Add</strong>.</p>
      </HelpItem>
      <HelpItem icon={Monitor} title="Desktop">
        <p>Open the directory in Chrome or Edge. Select the install icon in the address bar if available, or find the install option in the browser menu. Confirm the app name before installing.</p>
      </HelpItem>
      <HelpItem icon={WifiOff} title="When you’re offline">
        <p>An internet connection is required to browse profiles, view media or access your account. If the offline page appears, reconnect and try again.</p>
      </HelpItem>
    </div>
  </HelpPage>;
}
