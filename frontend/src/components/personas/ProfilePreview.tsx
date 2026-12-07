import Markdown from "markdown-to-jsx/react";
import { Icon } from "../ui/Icon";
import "../../styles/persona-details.css";

const profileOptions = {
  disableParsingRawHTML: true,
  overrides: { img: () => null, h1: "h4", h2: "h4", h3: "h4" },
} as const;

export function ProfilePreview({ label, profile }: { label: string; profile: string }) {
  return <details className="library-detail-profile">
    <summary>{label}<Icon name="chevron" /></summary>
    <Markdown className="library-profile-text" options={profileOptions}>{profile}</Markdown>
  </details>;
}
