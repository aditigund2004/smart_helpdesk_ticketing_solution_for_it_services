import React, { useEffect, useRef } from 'react';
import { Bold, Eraser, Italic, Link as LinkIcon, List, ListOrdered, Underline } from 'lucide-react';

export default function RichTextEditor({ value = '', onChange, placeholder = 'Write announcement details...' }) {
  const editorRef = useRef(null);

  useEffect(() => {
    const el = editorRef.current;
    if (!el) return;
    if (el.innerHTML !== value) {
      el.innerHTML = value || '';
    }
  }, [value]);

  const exec = (cmd, arg = null) => {
    if (!editorRef.current) return;
    editorRef.current.focus();
    document.execCommand(cmd, false, arg);
    onChange?.(editorRef.current.innerHTML);
  };

  const handleAddLink = () => {
    const url = window.prompt('Enter URL (https://...):');
    if (url && (url.startsWith('https://') || url.startsWith('http://') || url.startsWith('/'))) {
      exec('createLink', url);
    }
  };

  return (
    <div className="rte-wrapper">
      <div className="rte-toolbar" role="toolbar" aria-label="Formatting options">
        <button type="button" className="rte-btn" onClick={() => exec('bold')} title="Bold"><Bold size={14} /></button>
        <button type="button" className="rte-btn" onClick={() => exec('italic')} title="Italic"><Italic size={14} /></button>
        <button type="button" className="rte-btn" onClick={() => exec('underline')} title="Underline"><Underline size={14} /></button>
        <span className="rte-sep" />
        <button type="button" className="rte-btn" onClick={() => exec('insertUnorderedList')} title="Bullet list"><List size={14} /></button>
        <button type="button" className="rte-btn" onClick={() => exec('insertOrderedList')} title="Numbered list"><ListOrdered size={14} /></button>
        <span className="rte-sep" />
        <button type="button" className="rte-btn" onClick={handleAddLink} title="Insert link"><LinkIcon size={14} /></button>
        <button type="button" className="rte-btn" onClick={() => exec('removeFormat')} title="Clear formatting"><Eraser size={14} /></button>
      </div>
      <div
        ref={editorRef}
        className="rte-editor form-control"
        contentEditable
        role="textbox"
        aria-multiline="true"
        data-placeholder={placeholder}
        onInput={(e) => onChange?.(e.currentTarget.innerHTML)}
        suppressContentEditableWarning
      />
    </div>
  );
}
