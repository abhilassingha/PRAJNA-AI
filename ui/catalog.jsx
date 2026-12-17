import {
  LayoutDashboard,
  Folders,
  Upload,
  ShieldCheck,
  BrainCircuit,
  ScanLine,
  Layers3,
  FileChartColumn,
  Boxes,
  Settings,
} from "lucide-preact";

export const engines = [
  {
    name: "Privacy Engine",
    icon: ShieldCheck,
    tone: "teal",
    description: "Detect identifiers and reduce re-identification risk.",
    formats: ["CSV", "JSON"],
    milestone: 2,
  },
  {
    name: "Clinical Intelligence",
    icon: BrainCircuit,
    tone: "blue",
    description: "Review clinical notes and search cited references.",
    formats: ["TXT"],
    milestone: 3,
  },
  {
    name: "Multimodal Vision",
    icon: ScanLine,
    tone: "purple",
    description: "Explore chest X-ray scores and cited references.",
    formats: ["PNG", "JPG", "JPEG"],
    milestone: 4,
  },
  {
    name: "Data Refinery",
    icon: Layers3,
    tone: "amber",
    description: "Standardise and prepare datasets for AI training.",
    formats: ["PNG", "JPG", "JPEG"],
    milestone: 5,
  },
];
export const groups = [
  [
    "Workspace",
    { name: "Overview", icon: LayoutDashboard },
    { name: "Workspaces", icon: Folders },
    { name: "Data Import", icon: Upload },
  ],
  ["Engines", ...engines],
  [
    "System",
    { name: "Reports", icon: FileChartColumn },
    { name: "Model Management", icon: Boxes },
    { name: "Settings", icon: Settings },
  ],
];
export const pages = groups.flatMap((group) => group.slice(1));
export function Logo() {
  return (
    <div class="logo">
      <svg
        viewBox="0 0 54 54"
        width="45"
        height="45"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.65"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {[0, 45, 90, 135, 180, 225, 270, 315].map((a) => (
          <path
            transform={"rotate(" + a + " 27 27)"}
            d="M27 2 Q42 17 27 27 Q12 17 27 2Z"
          />
        ))}
        <circle cx="27" cy="27" r="4" fill="currentColor" />
      </svg>
      <div>
        PRAJÑA <span>AI</span>
        <small lang="sa">प्रज्ञा</small>
      </div>
    </div>
  );
}
export function Contours({ index }) {
  return (
    <svg
      class="contours"
      viewBox="0 0 200 90"
      fill="none"
      stroke="currentColor"
      strokeWidth=".72"
      aria-hidden="true"
    >
      {Array.from({ length: 21 }, (_, i) => (
        <path
          d={
            [
              `M0 ${55 + i * 2} C70 ${55 - i * 4} 108 ${108 - i * 4} 214 ${-3 + i * 3}`,
              `M0 47 C75 ${95 - i * 5} 74 ${-36 + i * 6} 116 40 S160 ${82 - i * 5} 210 ${3 + i * 3}`,
              `M0 ${60 + i} Q72 ${15 + i * 4} 120 ${47 - i * 1.6} T215 ${49 + i * 2}`,
              `M0 ${68 + i * 2} L94 ${20 + i * 2} L145 ${45 + i * 2} L211 ${10 + i * 2}`,
            ][index]
          }
        />
      ))}
    </svg>
  );
}
