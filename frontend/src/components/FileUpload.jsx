import { Upload, FileText } from "lucide-react";
import { useRef } from "react";

export default function FileUpload({ label, accept, file, onFileSelect, hint }) {
  const inputRef = useRef(null);

  function handleDrop(e) {
    e.preventDefault();
    const dropped = e.dataTransfer.files[0];
    if (dropped) onFileSelect(dropped);
  }

  function handleDragOver(e) {
    e.preventDefault();
  }

  return (
    <div className="form-group">
      {label && <label>{label}</label>}
      <div
        className={`upload-zone ${file ? "has-file" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
      >
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          style={{ display: "none" }}
          onChange={(e) => {
            if (e.target.files[0]) onFileSelect(e.target.files[0]);
          }}
        />
        {file ? (
          <>
            <FileText size={32} className="upload-icon" style={{ color: "var(--success)" }} />
            <div className="upload-text" style={{ color: "var(--success)" }}>
              {file.name}
            </div>
            <div className="upload-hint">Click to change</div>
          </>
        ) : (
          <>
            <Upload size={32} className="upload-icon" />
            <div className="upload-text">Drop file here or click to browse</div>
            {hint && <div className="upload-hint">{hint}</div>}
          </>
        )}
      </div>
    </div>
  );
}
