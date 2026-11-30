import React from "react";

interface AspenLogoProps {
  variant?: "dark-text" | "light-text";
  size?: "sm" | "md" | "lg";
  showWordmark?: boolean;
}

export const AspenLogo: React.FC<AspenLogoProps> = ({
  variant = "dark-text",
  size = "md",
  showWordmark = true,
}) => {
  const dimensions = {
    sm: { icon: 24, text: "1.2rem", gap: "0.2rem" },
    md: { icon: 32, text: "1.65rem", gap: "0.25rem" },
    lg: { icon: 40, text: "2.1rem", gap: "0.3rem" },
  }[size];

  const textColor = variant === "light-text" ? "#FFFFFF" : "#071A2F";

  return (
    <span
      style={{
        display: "inline-flex",
        alignItems: "baseline",
        gap: dimensions.gap,
        fontFamily: "'Helvetica Neue', Helvetica, Arial, sans-serif",
        fontWeight: 700,
        fontSize: dimensions.text,
        letterSpacing: "-0.035em",
        color: textColor,
        lineHeight: 1,
        userSelect: "none",
      }}
    >
      <svg
        width={dimensions.icon}
        height={dimensions.icon * 1.05}
        viewBox="0 0 42 44"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-label="Aspen"
        style={{
          alignSelf: "center",
          transform: "translateY(1px)",
          overflow: "visible",
        }}
      >
        <defs>
          {/* Left stroke: cyan/blue at bottom-left -> teal/green mid -> yellow at top */}
          <linearGradient
            id="aspenRibbonLeft"
            x1="7"
            y1="38"
            x2="23"
            y2="6"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stopColor="#0EA5E9" />
            <stop offset="35%" stopColor="#22D3EE" />
            <stop offset="62%" stopColor="#2DD4BF" />
            <stop offset="100%" stopColor="#FACC15" />
          </linearGradient>

          {/* Right stroke: golden yellow at top -> orange mid -> red-orange at bottom-right */}
          <linearGradient
            id="aspenRibbonRight"
            x1="21"
            y1="6"
            x2="35"
            y2="38"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stopColor="#FDE047" />
            <stop offset="45%" stopColor="#FB923C" />
            <stop offset="100%" stopColor="#F93816" />
          </linearGradient>

          {/* Subtle depth where the ribbons cross */}
          <filter id="aspenRibbonShadow" x="-20%" y="-20%" width="140%" height="140%">
            <feDropShadow
              dx="0"
              dy="1.5"
              stdDeviation="1.6"
              floodColor="#071A2F"
              floodOpacity="0.16"
            />
          </filter>
        </defs>

        {/* Left leg ascending to peak */}
        <path
          d="M9.5 35.5L20.2 8.5"
          stroke="url(#aspenRibbonLeft)"
          strokeWidth="8.2"
          strokeLinecap="round"
        />

        {/* Right leg descending from peak with overlap depth */}
        <path
          d="M21.2 8.5L32.5 35.5"
          stroke="url(#aspenRibbonRight)"
          strokeWidth="8.2"
          strokeLinecap="round"
          filter="url(#aspenRibbonShadow)"
        />

        {/* Translucent highlight lobe on the upper-left crossover */}
        <ellipse
          cx="18.2"
          cy="19.5"
          rx="5.2"
          ry="6.4"
          transform="rotate(-22 18.2 19.5)"
          fill="#34D399"
          fillOpacity="0.32"
        />
      </svg>

      {showWordmark && <span>spen</span>}
    </span>
  );
};