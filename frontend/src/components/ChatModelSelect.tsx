import type { ChatModel } from "../types";
interface Props {
  id: string;
  model: ChatModel;
  onChange: (model: ChatModel) => void;
  disabled: boolean;
}

export function ChatModelSelect({ id, model, onChange, disabled }: Props) {
  return (
      <div className="chat-page__model">
        <label htmlFor={id}>AI model</label>
        <select
          id={id}
          value={model}
          onChange={(event) => onChange(event.target.value as ChatModel)}
          disabled={disabled}
        >
          <optgroup label="API models">
            <option value="gemini-3.1-flash-lite">Gemini 3.1 Flash-Lite</option>
          </optgroup>
        </select>
      </div>
  );
}
