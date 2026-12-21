import Image from "next/image";

export function BrandIdentity({ name, logo, size = 40 }: { name: string; logo: string; size?: number }) {
  return <>
    <Image unoptimized src={logo} width={size} height={size} alt="" className="brand-emblem" />
    <strong className="brand-name">{name === "CityEscortFinder" ? <>City<b>Escort</b>Finder</> : name}</strong>
  </>;
}
