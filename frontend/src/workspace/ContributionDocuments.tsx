import { createContext, useContext, useEffect, useState, type ReactNode, type Dispatch, type SetStateAction } from "react";
import { useDocuments } from "../hooks/useDocuments";
type State = ReturnType<typeof useDocuments> & { files: File[]; setFiles: Dispatch<SetStateAction<File[]>> };
const Context = createContext<State | null>(null);
export function ContributionDocumentsProvider({ children, collection }: { children: ReactNode; collection?: string }) {
  const documents = useDocuments(true, false, collection);
  const [files, setFiles] = useState<File[]>([]);
  useEffect(() => {
    if (!files.length) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [files.length]);
  return <Context.Provider value={{ ...documents, files, setFiles }}>{children}</Context.Provider>;
}
export function useContributionDocuments() {
  const value = useContext(Context);
  if (!value) throw new Error("Contribution documents provider missing");
  return value;
}
