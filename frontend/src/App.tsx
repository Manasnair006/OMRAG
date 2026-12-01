import { Sidebar, TopBar, ChatList } from "./components/Shell";
import { ChatPanel } from "./components/ChatPanel";
import { useUI } from "./store/uiStore";
export default function App() {
  const page = useUI(s => s.page);
  return <div className="flex h-full"><Sidebar /><div className="flex min-w-0 flex-1 flex-col"><TopBar />
    <main className="flex min-h-0 flex-1">{page === "chat" ? <><ChatList /><div className="min-w-0 flex-1"><ChatPanel /></div></>
      : <div className="p-8"><h1 className="text-xl font-extrabold capitalize">{page}</h1><p className="text-text-muted">This screen isn’t built yet.</p></div>}</main></div></div>;
}
