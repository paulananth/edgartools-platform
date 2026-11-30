import { useChat } from '@ai-sdk/react';
import { DefaultChatTransport } from 'ai';
import { useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { executionPattern, type LoadMessage, type Progress } from './progress';
import { Trace, TraceLine, TraceTitle } from './trace';

const transport = new DefaultChatTransport<LoadMessage>({ api: '/api/chat' });

function Run({ run, where, state, summary, milestones }: Progress) {
  const status = state === 'Running' ? 'running' : state === 'Complete' ? undefined : 'error';
  return <article aria-label={`${where} load ${run}`}>
    <p className="label">{where} load · {run}</p>
    <div role="status"><strong data-status={status}>{state}</strong> — {summary}</div>
    {milestones.length > 0 && <details>
      <summary>Recent load milestones</summary>
      <Trace>{milestones.map((line, index) => <TraceLine key={index}>
        <TraceTitle>{line}</TraceTitle>
      </TraceLine>)}</Trace>
    </details>}
  </article>;
}

function Chat() {
  const { messages, sendMessage, stop, status, error, clearError } = useChat<LoadMessage>({ transport });
  const [execution, setExecution] = useState('');
  const [stopped, setStopped] = useState(false);
  const active = status === 'submitted' || status === 'streaming';
  function attach(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (active || !executionPattern.test(execution.trim())) return;
    setStopped(false);
    clearError();
    void sendMessage({ text: 'Follow this load' }, { body: { execution: execution.trim() } }).catch(() => {});
  }
  return <main>
    <header><span className="label">EdgarTools / Operations</span><h1>Load chat</h1>
      <p>Follow a local or AWS load as it runs. Watching does not change the load.</p></header>
    <section aria-label="Conversation">
      {messages.map(message => <div key={message.id}>
        {message.parts.map((part, index) => part.type === 'data-run-progress'
          ? <Run key={part.id} {...part.data} />
          : part.type === 'text' && <p key={index} className="user-message">{part.text}</p>)}
      </div>)}
      {status === 'submitted' && <p role="status">Connecting to the execution…</p>}
      {stopped && <p role="status">Stopped watching. This does not stop the load.</p>}
      {error && <p role="alert">{error.message}</p>}
    </section>
    <form onSubmit={attach}>
      <label htmlFor="execution">Execution ARN</label>
      <p id="hint">On AWS, the executionArn the start printed; on this machine, the value after “Load chat execution”.</p>
      <div className="actions">
        <input id="execution" aria-describedby="hint" value={execution} onChange={event => setExecution(event.target.value)} spellCheck={false} required />
        {active ? <button type="button" onClick={() => { setStopped(true); void stop(); }}>Stop watching</button>
          : <button type="submit" disabled={!executionPattern.test(execution.trim())}>Follow load</button>}
      </div>
    </form>
  </main>;
}

createRoot(document.getElementById('root')!).render(<Chat />);
