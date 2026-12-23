import React,{useEffect,useState,useRef} from "react"
export function Voice({messages}){
 const [note,setNote]=useState("")
 useEffect(()=>()=>window.speechSynthesis?.cancel(),[])
 const read=()=>{
    if(!window.speechSynthesis){setNote("Read aloud is unavailable here.");return}
    const m=messages.findLast(m=>!m.mine)
    if(!m){setNote("Ask for a dish first.");return}
    const lines=m.cart?.items||m.options||m.order?.items||[]
    const msg=new SpeechSynthesisUtterance([m.message,...lines.map(d=>d.name+", "+(d.total??d.price*d.quantity)+" rupees, listed allergens "+(d.allergens.join(", ")||"none")),m.cart?"Total "+m.cart.total+" rupees":""].join(". "))
    msg.onstart=()=>setNote("Reading aloud…")
    msg.onend=()=>setNote("Finished reading.")
    msg.onerror=()=>setNote("Playback stopped. Check audio output.")
    msg.lang="en-IN";window.speechSynthesis.cancel();window.speechSynthesis.speak(msg)
 }
 return <>{messages.some(m=>!m.mine)&&<button type="button" onClick={read}>Read last reply aloud</button>}{note&&<span role="status">{note}</span>}</>
}
export function Group({api,cart}){
 const [link,setLink]=useState(""),[menu,setMenu]=useState(null),[note,setNote]=useState(""),[pending,setPending]=useState(false)
 const code=new URLSearchParams(location.hash.slice(1)).get("join")
 async function action(kind,dish_id){
 setPending(true);setNote("")
 try{
 if(kind==="invite"){
 const data=await (await api("group",{})).json()
 setLink(location.origin+"/#join="+data.code)
 }else if(kind==="close"){await api("group",undefined,undefined,"DELETE");setLink("");setNote("Invite closed.")}
 else{
 const join=async id=>(await api("group/join",{code,dish_id:id})).json()
 if(dish_id){await join(dish_id);setNote("Added to the host’s cart. The host must confirm.")}
 setMenu(await join())
 }
 }catch(e){setNote(e.message)}finally{setPending(false)}
 }
 return <details className="extras" open={code?true:undefined}><summary>Group order</summary>
 {code?<><p>Join with your own diet and allergies. Only the host can order.</p><button disabled={pending} onClick={()=>action("join")}>See shared menu</button>
 {menu&&<><h3>{menu.restaurant}</h3>{!menu.dishes.length&&<p>No more dishes fit both profiles and the remaining budget.</p>}{menu.dishes.map(d=><div className="choice" key={d.id}>{d.name} · ₹{d.price}<p>{d.veg_type} · {d.allergens.join(", ")||"No listed allergens"}</p><button disabled={pending} onClick={()=>action("join",d.id)}>Add one</button></div>)}</>}</>:<>
 <p>Start a cart, then invite friends to add dishes from the same restaurant. {location.hostname==="127.0.0.1"||location.hostname==="localhost"?"Local links work only on this computer.":"Share only with invited guests in your city. Only the host can confirm."} Links expire after 30 minutes or when you clear or replace the cart.</p>
 <button disabled={pending||!cart?.items.length} onClick={()=>action("invite")}>Create invite</button>
 {link&&<><input aria-label="Invite link" readOnly value={link} onFocus={e=>e.target.select()}/><button onClick={()=>navigator.clipboard.writeText(link).then(()=>setNote("Copied.")).catch(()=>setNote("Select the link to copy it."))}>Copy link</button><button disabled={pending} onClick={()=>action("close")}>Close invite</button></>}</>}
 <p role="status">{note}</p></details>
}
