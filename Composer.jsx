import React,{useState,useRef,useEffect} from 'react'

export function Composer({input,setInput,busy,send,token}){
 const session=useRef(null),field=useRef(null)
 const [mode,setMode]=useState('idle'),[note,setNote]=useState(''),[seconds,setSeconds]=useState(0),[lang,setLang]=useState('en'),[level,setLevel]=useState(0)
 const [engine,setEngine]=useState('server')
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
 const recording=mode==='recording',active=mode!=='idle'
 function release(s){
   clearInterval(s.timer);clearTimeout(s.wait)
   if(s.rec){s.rec.onend=s.rec.onresult=s.rec.onerror=s.rec.onstart=null;s.rec.abort()}
   s.stream?.getTracks().forEach(t=>t.stop())
   s.node?.disconnect()
   s.source?.disconnect()
   if(s.ctx&&s.ctx.state!=='closed')s.ctx.close().catch(()=>{})
 }
 function cancel(){
   const s=session.current
   session.current=null
   if(s){s.controller.abort();release(s)}
   setMode('idle');setNote('')
 }
 useEffect(()=>()=>{const s=session.current;session.current=null;if(s){s.controller.abort();release(s)}},[])
 async function start(){
   if(session.current||busy)return
   if(!navigator.mediaDevices?.getUserMedia||!window.AudioContext){setNote('Microphone access is unavailable here. Open the HTTPS site in Chrome or Safari.');return}
   window.speechSynthesis?.cancel()
   const s={chunks:[],controller:new AbortController()}
   session.current=s;setMode('starting');setNote('');setSeconds(0);setLevel(0)
   try{
     s.wait=setTimeout(()=>{if(session.current===s){cancel();setNote("Microphone access timed out. Allow it in browser settings, or try Chrome or Safari.")}},20000)
     if(engine==='browser' && Recognition && lang!=='auto'){
       const rec=s.rec=new Recognition()
       rec.lang=lang==='hi'?'hi-IN':'en-IN'
       rec.continuous=false;rec.interimResults=false
       rec.onstart=()=>{
         if(session.current!==s)return
         clearTimeout(s.wait);setMode('recording');s.start=performance.now()
         s.timer=setInterval(()=>{const elapsed=Math.floor((performance.now()-s.start)/1000);setSeconds(elapsed);if(elapsed>=45)finish(s)},200)
       }
       rec.onresult=e=>{
         if(session.current!==s)return
         const words=Array.from(e.results).filter(r=>r.isFinal).map(r=>r[0].transcript.trim()).join(' ')
         if(words){s.received=true;setInput(old=>[old.trim(),words].filter(Boolean).join(' '))}
       }
       rec.onerror=e=>{
         if(session.current!==s)return
         cancel()
         setNote(e.error==='not-allowed'?'Allow microphone access in browser settings.':'Browser dictation failed. Choose Twiggy and try again.')
       }
       rec.onend=()=>{
         if(session.current!==s)return
         cancel();setNote(s.received?'Review quantities and allergies before sending.':'No speech detected. Try Twiggy transcription.')
         requestAnimationFrame(()=>field.current?.focus())
       }
       rec.start()
       return
     }
     s.ctx=new AudioContext()
     await s.ctx.resume()
     if(session.current!==s)return
     s.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true},video:false})
     if(session.current!==s){release(s);return}
     await s.ctx.audioWorklet.addModule('/mic.js')
     if(session.current!==s)return
     s.source=s.ctx.createMediaStreamSource(s.stream)
     s.node=new AudioWorkletNode(s.ctx,'twiggy-capture')
     s.node.port.onmessage=({data})=>{
       if(session.current!==s||s.stopped)return
       s.chunks.push(data)
       if(s.chunks.length%3===0)setLevel(Math.min(1,Math.max(...data.map(Math.abs))*5))
     }
     s.source.connect(s.node);s.node.connect(s.ctx.destination)
     s.stream.getAudioTracks()[0].onended=()=>{if(!s.stopped&&session.current===s)finish(s)}
     clearTimeout(s.wait);s.start=performance.now();setMode('recording')
     s.timer=setInterval(()=>{const n=Math.floor((performance.now()-s.start)/1000);setSeconds(n);if(n>=45)finish(s)},200)
   }catch(err){
     if(session.current!==s)return
     cancel()
     setNote(({NotAllowedError:'Mic access was denied. Allow the microphone in browser and Mac privacy settings, then try again.',NotFoundError:'No microphone found. Check your Mac’s sound input.',NotReadableError:'The mic is busy. Close other recording apps and try again.'})[err.name]||'This browser could not start the mic. Try Chrome or Safari, or use Mac Dictation.')
   }
 }
 async function finish(s){
   if(!s||s.stopped||session.current!==s)return
   s.stopped=true
   if(s.rec){
     clearInterval(s.timer);setMode('processing')
     s.wait=setTimeout(()=>{if(session.current===s){cancel();setNote('Dictation timed out. Try Twiggy transcription.')}},12000)
     s.rec.stop()
     return
   }
   const rate=s.ctx.sampleRate
   release(s);setMode('processing')
   try{
     const count=s.chunks.length*1024
     if(count<rate*.45)throw Error('Recording too short. Tap the mic and speak before stopping.')
     const offline=new OfflineAudioContext(1,Math.min(720000,Math.floor(count*16000/rate)),16000)
     const buf=offline.createBuffer(1,count,rate)
     s.chunks.forEach((c,i)=>buf.copyToChannel(c,0,i*1024))
     const src=offline.createBufferSource();src.buffer=buf;src.connect(offline.destination);src.start()
     const data=(await offline.startRendering()).getChannelData(0)
     const pcm=Int16Array.from(data,x=>Math.round(Math.max(-1,Math.min(1,x))*32767))
     const response=await fetch('/api/transcribe?language='+lang,{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/octet-stream'},body:pcm,signal:s.controller.signal})
     if(response.status===401)throw Error('Your session expired. Sign in again before recording.')
     if(response.status===429)throw Error('Too many recordings. Wait a minute and try again.')
     if([502,503,504].includes(response.status))throw Error('Voice input is temporarily unavailable. Try again in a moment.')
     const result=await response.json()
     if(!response.ok)throw Error(result.detail||'Could not transcribe. Please try again.')
     if(session.current!==s)return
     if(/^\s*\[music\]\s*$/i.test(result.text))throw Error("No clear speech detected. Please try again.")
     setInput(previous=>[previous.trim(),result.text].filter(Boolean).join(' '))
     setNote('Check dish names, quantities and allergies before sending.')
     requestAnimationFrame(()=>field.current?.focus())
   }catch(e){if(session.current===s)setNote(e.message||'Please try again.')}
   finally{if(session.current===s){session.current=null;setMode('idle')}}
 }
 return <div className="composeWrap">
 <div className="micStatus" role="status">
 {active?<><span>{recording?'Listening · 0:'+String(seconds).padStart(2,'0'):mode==='starting'?'Waiting for microphone…':'Transcribing…'}</span>
 {recording&&engine==="server"&&<meter aria-label="Mic level" min="0" max="1" value={level}/>}<button onClick={cancel}>Discard</button></>:note}</div>
 <form className="composer" onSubmit={e=>{e.preventDefault();if(!active&&!busy&&input.trim()){setNote('');send(input)}}}>
 <input ref={field} aria-label="Message" placeholder="What would you like?" value={input} readOnly={active} onChange={e=>{setInput(e.target.value);setNote('')}}/>
 <button className={'micButton '+(recording?'recording':'')} type="button" aria-label={recording?'Stop and transcribe':'Start voice input'} title={recording?'Stop and transcribe':'Dictate a message · up to 45 seconds'} disabled={busy||(active&&!recording)} onClick={()=>recording?finish(session.current):start()}>
 <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" aria-hidden="true">{recording?<rect x="5" y="5" width="14" height="14" rx="3" fill="currentColor"/>:<><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3"/></>}</svg>
 </button>
 <button className="on" disabled={busy||active||!input.trim()}>Send ↑</button>
 </form>
 <div className="language"><span>{engine==='browser'?'Browser may send audio to its speech provider.':'Audio goes to Twiggy · 45s max'}</span>
 {Recognition&&<select aria-label="Voice service" disabled={active} value={engine} onChange={e=>{setEngine(e.target.value);setNote('');if(e.target.value==='browser'&&lang==='auto')setLang('en')}}><option value="server">Twiggy</option><option value="browser">Browser dictation</option></select>}<select aria-label="Dictation language" disabled={active} value={lang} onChange={e=>setLang(e.target.value)}><option value="en">English</option><option value="hi">Hindi</option>{engine==='server'&&<option value="auto">Auto detect</option>}</select></div>
 </div>
}
