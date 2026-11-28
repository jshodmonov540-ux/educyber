"use client";

import React, { useState } from "react";

interface LabVisualProps {
  labType?: string;
  category?: string;
  title: string;
  className?: string;
}

function resolveLabAsset(labType?: string, category?: string, title?: string): string {
  const haystack = `${labType || ""} ${category || ""} ${title || ""}`.toLowerCase();
  if (haystack.includes("docker")) return "/images/labs/docker-env.svg";
  if (haystack.includes("vm") || haystack.includes("virtual")) return "/images/labs/virtual-machine.svg";
  if (haystack.includes("network") || haystack.includes("scan")) return "/images/labs/network-scanning.svg";
  if (haystack.includes("web") || haystack.includes("sqli") || haystack.includes("xss")) {
    return "/images/labs/web-pentest.svg";
  }
  if (haystack.includes("forensic") || haystack.includes("file_based") || haystack.includes("osint")) {
    return "/images/labs/digital-forensics.svg";
  }
  return "/images/labs/linux-terminal.svg";
}

export function LabVisual({ labType, category, title, className = "" }: LabVisualProps) {
  const [src, setSrc] = useState(resolveLabAsset(labType, category, title));

  return (
    <div className={`relative aspect-video w-full overflow-hidden bg-[#0B1220] ${className}`}>
      <img
        src={src}
        alt={title}
        loading="lazy"
        onError={() => {
          if (src !== "/images/labs/linux-terminal.svg") {
            setSrc("/images/labs/linux-terminal.svg");
          }
        }}
        className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
      />
    </div>
  );
}
