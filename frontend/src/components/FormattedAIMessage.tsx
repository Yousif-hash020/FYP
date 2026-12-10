import React from "react";

function renderFormattedInline(text: string): React.ReactNode[] {
  // Regex to match **bold**, *italic*, and `code`
  const regex = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  const parts = text.split(regex);

  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length >= 4) {
      return (
        <strong key={i} className="font-semibold text-[#F1F5F9]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length >= 2) {
      return (
        <em key={i} className="italic text-[#B8C4D6]">
          {part.slice(1, -1)}
        </em>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
      return (
        <code
          key={i}
          className="bg-[#202C42] text-[#FBBF24] border border-[#303D52] px-1.5 py-0.5 rounded font-mono text-[13px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <span key={i}>{part}</span>;
  });
}

export function FormattedAIMessage({ text }: { text: string }) {
  if (!text) return null;

  const lines = text.split("\n");
  const elements: React.ReactNode[] = [];
  let currentList: React.ReactNode[] = [];

  const flushList = () => {
    if (currentList.length > 0) {
      elements.push(
        <ul key={`list-${elements.length}`} className="my-1.5 space-y-1">
          {currentList}
        </ul>
      );
      currentList = [];
    }
  };

  lines.forEach((line, idx) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList();
      elements.push(<div key={`spacer-${idx}`} className="h-1.5" />);
      return;
    }

    if (trimmed.startsWith("### ")) {
      flushList();
      elements.push(
        <h4
          key={`h4-${idx}`}
          className="font-semibold text-[15px] text-[#60A5FA] mt-3 mb-1"
        >
          {renderFormattedInline(trimmed.slice(4))}
        </h4>
      );
      return;
    }

    if (trimmed.startsWith("• ") || trimmed.startsWith("- ")) {
      const itemText = trimmed.slice(2);
      currentList.push(
        <li
          key={`li-${idx}`}
          className="ml-4 list-disc text-[#F1F5F9] leading-relaxed text-sm"
        >
          {renderFormattedInline(itemText)}
        </li>
      );
      return;
    }

    flushList();
    elements.push(
      <p key={`p-${idx}`} className="my-1.5 leading-relaxed text-sm text-[#F1F5F9]">
        {renderFormattedInline(trimmed)}
      </p>
    );
  });

  flushList();

  return <div className="space-y-0.5">{elements}</div>;
}
