import { Link, type Href } from "expo-router";
import { useState, type ReactNode } from "react";
import { Pressable, type ViewStyle } from "react-native";

/** A styled link whose web hover state is merged into a plain style object. */
export function LinkPressable({
  href,
  label,
  style,
  hoverStyle,
  external = false,
  children,
}: {
  href: Href;
  label?: string;
  style: ViewStyle;
  hoverStyle?: ViewStyle;
  external?: boolean;
  children: ReactNode;
}) {
  const [hovered, setHovered] = useState(false);
  return (
    <Link
      href={href}
      asChild
      {...(external ? { target: "_blank" as const, rel: "noopener" } : {})}
    >
      <Pressable
        accessibilityLabel={label}
        onHoverIn={() => setHovered(true)}
        onHoverOut={() => setHovered(false)}
        style={{ ...style, ...(hovered && hoverStyle ? hoverStyle : {}) }}
      >
        {children}
      </Pressable>
    </Link>
  );
}
