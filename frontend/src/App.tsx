import { useEffect, useState } from "react";
import { Bot, Plus, Send, Settings2, Trash2, Users, CheckCircle2, LoaderCircle, Brain } from "lucide-react";

const API = `${import.meta.env.VITE_API_URL || (window.location.port === "5173" ? "http://localhost:8000" : window.location.origin)}/api`;
type Agent = { id:string; name:string; role:string; instructions:string; model:string; enabled:number };
type Message = { id:number; role:string; agent_id:string|null; content:string; created_at:string };
type Result = { agent_id:string; agent_name:string; status:string; content:string };

export default function App() {
  const [agents,setAgents] = useState<Agent[]>([]);
  const [messages,setMessages] = useState<Message[]>([]);
  const [draft,setDraft] = useState("");
  const [busy,setBusy] = useState(false);
  const [showForm,setShowForm] = useState(false);
  const [name,setName] = useState("");
  const [role,setRole] = useState("general");
  const [instructions,setInstructions] = useState("");
  const [results,setResults] = useState<Result[]>([]);
  const [error,setError] = useState("");
  const [memories,setMemories] = useState<any[]>([]);
  const [showMemoryForm,setShowMemoryForm] = useState(false);
  const [memoryTitle,setMemoryTitle] = useState("");
  const [memoryContent,setMemoryContent] = useState("");

  async function refresh() {
    try {
      const [a,m,mem] = await Promise.all([fetch(API+"/agents"),fetch(API+"/messages"),fetch(API+"/memories")]);
      if (!a.ok || !m.ok || !mem.ok) throw new Error("API 请求失败");
      setAgents(await a.json()); setMessages(await m.json()); setMemories(await mem.json());
    } catch { setError("无法连接后端。请先启动 FastAPI（localhost:8000）。"); }
  }
  useEffect(()=>{ void refresh(); },[]);

  async function addAgent(e:React.FormEvent) {
    e.preventDefault();
    const res=await fetch(API+"/agents",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name,role,instructions,model:"default",enabled:true})});
    if(res.ok){setName("");setInstructions("");setShowForm(false);await refresh();}
  }
  async function toggle(a:Agent) {
    await fetch(API+"/agents/"+a.id,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({...a,enabled:!a.enabled})}); await refresh();
  }
  async function remove(a:Agent) {
    if(confirm("确定删除 "+a.name+"？")){await fetch(API+"/agents/"+a.id,{method:"DELETE"});await refresh();}
  }
  async function saveMemory(e:React.FormEvent) {
    e.preventDefault();
    const res=await fetch(API+"/memories",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({title:memoryTitle,content:memoryContent,category:"note",scope:"global"})});
    if(res.ok){setMemoryTitle("");setMemoryContent("");setShowMemoryForm(false);await refresh();} else {setError("保存记忆失败");}
  }
  async function send(e:React.FormEvent) {
    e.preventDefault(); if(!draft.trim()||busy)return;
    const content=draft.trim();setDraft("");setBusy(true);setResults([]);setError("");
    try {
      const res=await fetch(API+"/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({content})});
      const data=await res.json(); if(!res.ok)throw new Error(data.detail||"执行失败");
      setResults(data.results||[]); await refresh();
    } catch(err){setError(err instanceof Error?err.message:"请求失败");}
    finally{setBusy(false);}
  }

  return <div className="shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-icon"><Bot size={22}/></div><div><b>PERSONAL BUTLER</b><small>YOUR PERSONAL AI TEAM</small></div></div>
      <div className="side-label">WORKSPACE</div>
      <div className="nav active"><Users size={17}/> 个人管家 <span className="live-dot"/></div>
      <div className="agents-head"><span>我的数字人 · {agents.length}</span><button className="icon-btn" onClick={()=>setShowForm(!showForm)} title="添加数字人"><Plus size={17}/></button></div>
      <div className="agent-list">{agents.map(a=><div className="agent-row" key={a.id}><span className={a.enabled?"agent-dot":"agent-dot off"}/><div className="agent-meta"><b>{a.name}</b><small>{a.role}</small></div><button className="tiny" onClick={()=>toggle(a)} title="启用/停用">{a.enabled?"ON":"OFF"}</button><button className="tiny danger" onClick={()=>remove(a)} title="删除"><Trash2 size={13}/></button></div>)}</div>
      {showForm&&<form className="agent-form" onSubmit={addAgent}><input placeholder="Agent 名称" value={name} onChange={e=>setName(e.target.value)} required/><input placeholder="角色，如 research" value={role} onChange={e=>setRole(e.target.value)}/><textarea placeholder="系统指令（可选）" value={instructions} onChange={e=>setInstructions(e.target.value)}/><button className="primary" type="submit">创建 Agent</button></form>}
      <div className="agents-head"><span>个人记忆 · {memories.length}</span><button className="icon-btn" onClick={()=>setShowMemoryForm(!showMemoryForm)} title="添加记忆"><Brain size={16}/></button></div>
      {showMemoryForm&&<form className="agent-form" onSubmit={saveMemory}><input placeholder="记忆标题" value={memoryTitle} onChange={e=>setMemoryTitle(e.target.value)} required/><textarea placeholder="值得长期记住的偏好、目标或事实" value={memoryContent} onChange={e=>setMemoryContent(e.target.value)} required/><button className="primary" type="submit">保存到长期记忆</button></form>}
      <div className="sidebar-foot"><span className="green-dot"/> LOCAL WORKSPACE <small>PERSONAL AGENT · MVP</small></div>
    </aside>
    <main className="main">
      <header><div><div className="eyebrow">PERSONAL ASSISTANT WORKSPACE</div><h1>个人管家</h1><p>你的个人助手，帮你持续处理工作、学习与生活事务。</p></div><div className="header-status"><span className="green-dot"/> SYSTEM READY <Settings2 size={16}/></div></header>
      <section className="conversation">
        <div className="date-line"><span/> PERSONAL CONVERSATION <span/></div>
        {messages.length===0&&<div className="welcome"><div className="welcome-icon"><Bot size={30}/></div><h2>你的个人助手已就位</h2><p>告诉管家你想完成什么；默认由个人管家接待，也可以通过 @数字人 指定专业角色。</p><div className="suggestions"><button onClick={()=>setDraft("帮我分析一个新产品的市场机会")}>分析产品市场机会 ↗</button><button onClick={()=>setDraft("帮我研究最新的 Agent 技术趋势")}>研究 Agent 技术趋势 ↗</button></div></div>}
        {messages.map(m=><div className={"message "+m.role} key={m.id}><div className="avatar">{m.role==="user"?"你":m.role==="agent"?"A":"B"}</div><div className="bubble"><div className="msg-meta">{m.role==="user"?"YOU":m.role==="agent"?"AGENT":"BUTLER"} · {m.created_at}</div><div className="msg-content">{m.content}</div></div></div>)}
        {busy&&<div className="working"><LoaderCircle className="spin" size={17}/> 正在并行调度 {agents.filter(a=>a.enabled).length} 个 Agent…</div>}
        {results.length>0&&<div className="result-panel"><div className="result-title"><CheckCircle2 size={16}/> EXECUTION SUMMARY</div>{results.map(r=><div className="result" key={r.agent_id}><b>{r.agent_name}</b><span className={r.status}>{r.status}</span><p>{r.content}</p></div>)}</div>}
        {error&&<div className="error">{error}</div>}
      </section>
      <form className="composer" onSubmit={send}><div className="composer-top"><span>和你的个人管家说说话</span><span>{agents.filter(a=>a.enabled).length} 数字人已启用</span></div><div className="composer-input"><textarea value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();void send(e as unknown as React.FormEvent);}}} placeholder="描述你想完成的任务…（Enter 发送，Shift + Enter 换行）"/><button className="send" disabled={busy||!draft.trim()}><Send size={17}/></button></div></form>
      <footer>PERSONAL BUTLER <span>·</span> BUILT FOR YOUR WORKFLOW</footer>
    </main>
  </div>;
}
