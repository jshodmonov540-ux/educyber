"use client";

import React, { useState } from "react";

interface CourseCoverProps {
  coverUrl?: string | null;
  title: string;
  category?: string;
  className?: string;
}

function resolveCourseAsset(category?: string, title?: string): string {
  const haystack = `${category || ""} ${title || ""}`.toLowerCase();
  if (haystack.includes("network")) return "/images/courses/network-fundamentals.svg";
  if (haystack.includes("linux")) return "/images/courses/linux-administration.svg";
  if (haystack.includes("python")) return "/images/courses/python-cybersecurity.svg";
  if (haystack.includes("web") || haystack.includes("owasp")) return "/images/courses/web-security.svg";
  if (haystack.includes("pentest") || haystack.includes("penetration") || haystack.includes("red")) {
    return "/images/courses/penetration-testing.svg";
  }
  if (haystack.includes("soc") || haystack.includes("blue") || haystack.includes("monitor")) {
    return "/images/courses/soc-analyst.svg";
  }
  if (haystack.includes("forensic") || haystack.includes("osint")) return "/images/courses/digital-forensics.svg";
  if (haystack.includes("cloud") || haystack.includes("aws") || haystack.includes("docker")) {
    return "/images/courses/cloud-security.svg";
  }
  return "/images/courses/default-cyber.svg";
}

export function CourseCover({ coverUrl, title, category, className = "" }: CourseCoverProps) {
  const initialSrc = coverUrl && coverUrl.trim() ? coverUrl : resolveCourseAsset(category, title);
  const [src, setSrc] = useState(initialSrc);

  return (
    <div className={`relative aspect-video w-full overflow-hidden bg-[#0B1220] ${className}`}>
      <img
        src={src}
        alt={title}
        loading="lazy"
        onError={() => {
          if (src !== "/images/courses/default-cyber.svg") {
            setSrc("/images/courses/default-cyber.svg");
          }
        }}
        className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
      />
    </div>
  );
}
