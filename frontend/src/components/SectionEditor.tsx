import {
  forwardRef,
  useContext,
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import { EditorContent, useEditor, type JSONContent } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import Table from "@tiptap/extension-table";
import TableRow from "@tiptap/extension-table-row";
import TableCell from "@tiptap/extension-table-cell";
import TableHeader from "@tiptap/extension-table-header";
import { Bold, Italic, List, ListOrdered, Table2 } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, must, type Section } from "../lib/api";
import { SaveBeforeNavigation } from "../lib/navigation";
import { Button, ErrorState } from "./ui";

const extensions = () => [
  StarterKit.configure({
    heading: { levels: [1, 2, 3] },
    code: false,
    codeBlock: false,
    blockquote: false,
    horizontalRule: false,
    strike: false,
    hardBreak: false,
  }),
  Table.configure({ resizable: false }),
  TableRow,
  TableCell,
  TableHeader,
];
export function unsupportedHTML(html: string) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const allowed = new Set([
    "P",
    "B",
    "STRONG",
    "I",
    "EM",
    "H1",
    "H2",
    "H3",
    "UL",
    "OL",
    "LI",
    "TABLE",
    "TBODY",
    "THEAD",
    "TR",
    "TH",
    "TD",
    "DIV",
    "SPAN",
  ]);
  return Array.from(doc.body.querySelectorAll("*")).some(
    (el) =>
      !allowed.has(el.tagName) ||
      Array.from(el.attributes).some(
        (attr) => !["class", "colspan", "rowspan", "start"].includes(attr.name),
      ) ||
      ["colspan", "rowspan"].some(
        (attr) => el.hasAttribute(attr) && el.getAttribute(attr) !== "1",
      ) ||
      (el.tagName === "OL" &&
        el.hasAttribute("start") &&
        el.getAttribute("start") !== "1"),
  );
}
export type EditorHandle = {
  flush: () => Promise<void>;
  replace: (section: Section) => void;
};
export const SectionEditor = forwardRef<
  EditorHandle,
  { uuid: string; section: Section; onStatus: (status: string) => void }
>(({ uuid, section, onStatus }, ref) => {
  const queryClient = useQueryClient();
  const registerSave = useContext(SaveBeforeNavigation);
  const version = useRef(section.current_version);
  const pending = useRef<JSONContent>();
  const inFlight = useRef<Promise<void>>();
  const dirty = useRef(false);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState<unknown>();
  const flush = useCallback(async () => {
    if (inFlight.current) return inFlight.current;
    const task = (async () => {
      while (pending.current) {
        const content = pending.current;
        pending.current = undefined;
        onStatus("Saving…");
        try {
          const saved = await must(
            api.PUT("/api/v1/proposals/{uuid}/sections/{key}", {
              params: { path: { uuid, key: section.key } },
              body: { content, base_version: version.current },
            }),
          );
          version.current = saved.current_version;
          setError(undefined);
          if (!pending.current) {
            dirty.current = false;
            onStatus(`Draft v${version.current} — saved`);
          }
          await queryClient.invalidateQueries({
            queryKey: ["versions", uuid, section.key],
          });
          await queryClient.invalidateQueries({ queryKey: ["proposal", uuid] });
        } catch (e) {
          if (!pending.current) pending.current = content;
          setError(e);
          onStatus("Save failed — your edits are still in the editor");
          throw e;
        }
      }
    })();
    inFlight.current = task;
    try {
      await task;
    } finally {
      inFlight.current = undefined;
    }
  }, [uuid, section.key, onStatus, queryClient]);
  useEffect(() => registerSave?.(flush), [registerSave, flush]);
  const editor = useEditor({
    extensions: extensions(),
    content: section.content as JSONContent,
    editorProps: {
      attributes: {
        "aria-label": "Proposal section content",
        role: "textbox",
        "aria-multiline": "true",
      },
      handlePaste: (_view, event) => {
        const html = event.clipboardData?.getData("text/html");
        if (html && unsupportedHTML(html)) {
          toast.error(
            "Paste rejected: use headings 1–3, paragraphs, bold, italic, lists and simple tables. Paste plain text to remove other formatting.",
          );
          return true;
        }
        return false;
      },
      handleDrop: (_view, event) => {
        if (
          event.dataTransfer?.files.length ||
          unsupportedHTML(event.dataTransfer?.getData("text/html") || "")
        ) {
          toast.error("Unsupported dropped content");
          return true;
        }
        return false;
      },
    },
    onUpdate: ({ editor }) => {
      pending.current = editor.getJSON();
      dirty.current = true;
      setRevision((value) => value + 1);
      onStatus("Unsaved changes");
    },
  });
  useEffect(() => {
    if (!revision) return;
    const timer = setTimeout(() => void flush().catch(() => {}), 700);
    return () => clearTimeout(timer);
  }, [revision, flush]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (dirty.current) {
        event.preventDefault();
        event.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, []);
  useEffect(
    () => () => {
      void flush().catch(() => {});
    },
    [flush],
  );
  useImperativeHandle(
    ref,
    () => ({
      flush,
      replace: (saved) => {
        version.current = saved.current_version;
        pending.current = undefined;
        dirty.current = false;
        editor?.commands.setContent(saved.content as JSONContent);
        onStatus(`Draft v${saved.current_version} — saved`);
      },
    }),
    [flush, editor, onStatus],
  );
  if (!editor) return null;
  return (
    <div className="editor glass-panel overflow-hidden rounded-xl border border-border bg-surface">
      {!!error && (
        <div className="p-3">
          <ErrorState
            error={error}
            retry={() => void flush().catch(() => {})}
          />
        </div>
      )}
      <div
        className="editor-toolbar flex flex-wrap gap-1 border-b border-border bg-background/50 p-2"
        role="toolbar"
        aria-label="Editor formatting"
      >
        <Button
          variant="secondary"
          className="px-3"
          aria-label="Bold"
          aria-pressed={editor.isActive("bold")}
          onClick={() => editor.chain().focus().toggleBold().run()}
        >
          <Bold size={17} />
        </Button>
        <Button
          variant="secondary"
          className="px-3"
          aria-label="Italic"
          aria-pressed={editor.isActive("italic")}
          onClick={() => editor.chain().focus().toggleItalic().run()}
        >
          <Italic size={17} />
        </Button>
        <Button
          variant="secondary"
          aria-pressed={editor.isActive("heading", { level: 2 })}
          onClick={() =>
            editor.chain().focus().toggleHeading({ level: 2 }).run()
          }
        >
          Heading 2
        </Button>
        <Button
          variant="secondary"
          className="px-3"
          aria-label="Bullet list"
          aria-pressed={editor.isActive("bulletList")}
          onClick={() => editor.chain().focus().toggleBulletList().run()}
        >
          <List size={18} />
        </Button>
        <Button
          variant="secondary"
          className="px-3"
          aria-label="Ordered list"
          aria-pressed={editor.isActive("orderedList")}
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
        >
          <ListOrdered size={18} />
        </Button>
        <Button
          variant="secondary"
          className="px-3"
          aria-label="Insert table"
          onClick={() =>
            editor
              .chain()
              .focus()
              .insertTable({ rows: 3, cols: 2, withHeaderRow: true })
              .run()
          }
        >
          <Table2 size={17} />
        </Button>
        {editor.isActive("table") && (
          <>
            <Button
              variant="secondary"
              onClick={() => editor.chain().focus().addRowAfter().run()}
            >
              Add row
            </Button>
            <Button
              variant="secondary"
              onClick={() => editor.chain().focus().deleteTable().run()}
            >
              Delete table
            </Button>
          </>
        )}
      </div>
      <EditorContent editor={editor} />
      <div className="border-t border-border px-5 py-3 text-xs text-muted">
        Headings 1–3 · Bold & italic · Lists · Simple tables
      </div>
    </div>
  );
});
SectionEditor.displayName = "SectionEditor";
export function ContentPreview({
  content,
}: {
  content: Record<string, unknown>;
}) {
  const editor = useEditor({
    extensions: extensions(),
    content: content as JSONContent,
    editable: false,
  });
  return (
    <div className="editor">
      <EditorContent editor={editor} />
    </div>
  );
}
