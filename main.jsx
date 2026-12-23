import React, { useState, useRef, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";
import {Restaurants} from "./Restaurants.jsx";
import {SmartSearch} from "./SmartSearch.jsx";
import {Composer} from "./Composer.jsx";
import {Group,Voice} from "./Extras.jsx";
const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const allergies = [
  "peanut",
  "tree_nut",
  "dairy",
  "egg",
  "soy",
  "shellfish",
  "gluten",
];
const defaults = {
  city: cities[0],
  diet: "veg",
  budget: 500,
  allergens: [],
  address: "City centre",
};
function App() {

  const [key, setKey] = useState(""),
    [p, setP] = useState(defaults),
    [mode, setMode] = useState("Demo"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [messages, setMessages] = useState([]),
    [trace, setTrace] = useState([]),
    [input, setInput] = useState("");
  const [cart,setCart]=useState(null),[partial,setPartial]=useState(""),[watch,setWatch]=useState("");
  useEffect(()=>{
    if(!key){setCart(null);setWatch("");return}
    let alive=true;
    async function refresh(){
      try{const c=await (await api("cart",undefined,key,"GET")).json();if(alive)setCart(c)}
      catch{if(alive)setCart(null)}
    }
    if(!busy)refresh()
    const timer=setInterval(refresh,10000)
    return ()=>{alive=false;clearInterval(timer)}
  },[key,busy])
  useEffect(()=>{
    if(!watch||!key)return
    const ctrl=new AbortController()
    async function listen(){
      const res=await fetch("/api/orders/"+watch+"/events",{headers:{Authorization:"Bearer "+key},signal:ctrl.signal})
      if(!res.ok)return
      let buffer=""
      for await(const piece of res.body.pipeThrough(new TextDecoderStream())){
        buffer+=piece
        const frames=buffer.split("\n\n");buffer=frames.pop()
        for(const frame of frames)if(frame.startsWith("data: ")){
          const order=JSON.parse(frame.slice(6))
          setMessages(ms=>ms.map(m=>m.order?.order_id===watch?{...m,order,message:"Order "+order.status.toLowerCase().replaceAll("_"," ")+" · ₹"+order.total}:m))
        }
      }
    }
    listen().catch(()=>{})
    return ()=>ctrl.abort()
  },[watch,key])
  const end = useRef(null);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);
  async function api(path, data, k = key, method = "POST") {
    const r = await fetch("/api/" + path, {
      method,
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + k,
      },
      body: JSON.stringify(data),
    });
    if (!r.ok) {
      let e = await r.json();
      throw Error(
        typeof e.detail === "string"
          ? e.detail
          : "Check your profile values and try again.",
      );
    }
    return r;
  }
  async function enter(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = Object.fromEntries(new FormData(e.target));
      const postal = String(user.postal || "").trim();
      delete user.postal;
      const profile = {...p, budget: Number(p.budget)};
      if (mode !== "Log in") {
        if ((p.lat == null) !== (p.lng == null)) throw Error("Enter both GPS coordinates or clear them to use the city estimate.");
        if (postal && !p.address.trim().endsWith(postal)) profile.address = p.address.trim() + ", " + postal;
      }
      const { token } = await (
        await api(
          mode === "Demo"
            ? "eval/token"
            : mode === "Log in"
              ? "login"
              : "signup",
          mode === "Demo" ? profile : { ...user, profile },
        )
      ).json();
      setP(await (await api("profile", undefined, token, "GET")).json());
      setKey(token);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function send(text) {
    if (!text.trim() || busy) return;
    setInput("");
    setBusy(true);
    setError("");
    setTrace([]);setPartial("");
    setMessages((m) => [...m, { mine: true, message: text }]);
    try {
      const stream = (await api("chat", { text })).body.pipeThrough(
        new TextDecoderStream(),
      );
      let buffer = "",
        calls = [];
      for await (const chunk of stream) {
        buffer += chunk;
        let parts = buffer.split("\n");
        buffer = parts.pop();
        for (const line of parts) {
          const x = JSON.parse(line);
          if(x.delta){setPartial(v=>v+x.delta);continue}
          if(x.excluded)setP(p=>({...p,allergens:x.excluded}))
          if(x.order)setWatch(x.order.order_id)
          if (x.tool) {
            calls.push(x);
            setTrace([...calls]);
          } else setMessages((m) => [...m, { ...x, calls: [...calls] }]);
        }
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const field = (k) => ({
    value: p[k],
    onChange: (e) =>
      setP({
        ...p,
        ...(["city","address"].includes(k)?{lat:null,lng:null}:{}),
        [k]: k === "budget" ? e.target.value.replace(/^0+(?=\d)/, "") : e.target.value,
      }),
  });
  return (
    <>
      <header>
        <strong>
          <i>✳</i> Twiggy Genie
        </strong>
        <span>SIMULATED ORDERS　·　No real purchases</span>
      </header>
      {!key ? (
        <main className="welcome">
          <section>
            <small>{location.hash.includes("join=")?"GROUP INVITATION · Choose your own profile to join":"YOUR FOOD ASSISTANT"}</small>
            <h1>
              What are you
              <br />
              hungry <em>for?</em>
            </h1>
            <p>Explore 120 restaurants and 3,000 dish listings across six cities using the India AI Open dataset.</p>
            <div className="sample">
              “Something spicy under ₹300, in 30 minutes.”
            </div>
          </section>
          <form onSubmit={enter} className="panel">
            <nav>
              {["Demo", "Sign up", "Log in"].map((x) => (
                <button
                  type="button"
                  className={mode === x ? "on" : ""}
                  key={x}
                  onClick={() => setMode(x)}
                >
                  {x}
                </button>
              ))}
            </nav>
            {mode !== "Demo" && (
              <>
                <label>
                  Username
                  <input required minLength="3" name="username" />
                </label>
                <label>
                  Password
                  <input
                    required
                    minLength="8"
                    type="password"
                    name="password"
                  />
                </label>
              </>
            )}
            {mode !== "Log in" && (
              <>
                <div className="row">
                  <label>
                    City
                    <select {...field("city")}>
                      {cities.map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Diet
                    <select {...field("diet")}>
                      {["veg", "jain", "eggetarian", "nonveg"].map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </label>
                </div>
                <label>
                  Delivery address
                  <input required {...field("address")} />
                </label>
                <label>
                  Postal PIN code (optional)
                  <input name="postal" type="text" inputMode="numeric" maxLength={6} pattern="[1-9][0-9]{5}" placeholder="6-digit PIN code" title="Enter a six-digit Indian postal PIN code" autoComplete="postal-code"/>
                </label>
                <details><summary>GPS coordinates (optional)</summary>
                  <p>For a more precise ETA, use your location or enter both coordinates. Leave both blank for the city estimate.</p>
                  <div style={{display:"flex",gap:8}}>
                  {["lat","lng"].map(k=><input key={k} type="number" min={k==="lat"?-90:-180} max={k==="lat"?90:180} step="any" aria-label={k==="lat"?"Latitude":"Longitude"} placeholder={k==="lat"?"Latitude":"Longitude"} value={p[k]??""} onChange={e=>setP({...p,[k]:e.target.value===""?null:Number(e.target.value)})}/>)}
                  </div>
                <button type="button" onClick={()=>{
                  if(!navigator.geolocation){setError("Location unavailable. Enter coordinates manually.");return}
                  const before=p
                  navigator.geolocation.getCurrentPosition(({coords})=>{
                    setP(old=>old===before?{...old,lat:+coords.latitude.toFixed(5),lng:+coords.longitude.toFixed(5)}:old)
                    setError("")
                  },()=>setError("Location unavailable. Enter coordinates or use the city estimate."),{timeout:10000})
                }}>Use my location for delivery</button>
                <button type="button" onClick={()=>{setP({...p,lat:null,lng:null});setError("")}}>Clear GPS coordinates</button>
                </details>
                <label>
                  Order limit (₹)
                  <input type="text" inputMode="numeric" pattern="[1-9][0-9]{0,5}|1000000" title="Enter a whole rupee amount from 1 to 1000000" required {...field("budget")} />
                </label>
                <label>Avoid allergens</label>
                {allergies.map((x) => (
                  <button
                    type="button"
                    key={x}
                    aria-pressed={p.allergens.includes(x)}
                    className={p.allergens.includes(x) ? "on" : ""}
                    onClick={() =>
                      setP({
                        ...p,
                        allergens: p.allergens.includes(x)
                          ? p.allergens.filter((a) => a !== x)
                          : [...p.allergens, x],
                      })
                    }
                  >
                    {x.replace("_", " ")}
                  </button>
                ))}
                <p>
                  Without GPS, ETA uses the city centre. The PIN code is saved with your address. Allergen checks use catalogue labels
                  only.
                </p>
              </>
            )}
            <button className="primary" disabled={busy}>
              {mode === "Demo" ? "Start ordering" : mode} →
            </button>
            {error && <p role="alert">{error}</p>}
          </form>
        </main>
      ) : (
        <main className="chat">
          <aside>
            <small>DELIVER TO</small>
            <h2>{p.city}</h2>
            {p.address}
            <hr />
            {p.diet} · ₹{p.budget} limit
            <p>Avoiding {p.allergens.join(", ") || "no listed allergens"}</p>
            <hr/><small>LIVE CART</small>
            <div aria-live="polite">{!cart?<p>Checking cart…</p>:cart.items.length===0?<p>Your cart is empty.</p>:<>
              {cart.items.map(d=><p key={d.id}>{d.quantity} × {d.name}<br/>{d.restaurant}</p>)}
              <strong>₹{cart.total} · {cart.eta} min</strong>
              <p>{p.lat!=null?"Estimated from your GPS coordinates":"Estimated from the city centre"}</p>
              <button disabled={busy} onClick={()=>send("View cart")}>Review</button>
              <button disabled={busy} onClick={()=>send("Clear")}>Clear</button>
            </>}</div><hr/>
            <button
              disabled={busy}
              onClick={async () => {
                try {await api("logout",{})} catch(e){setError("Could not sign out on the server. Try again.");return}
                setKey("");
                setP(defaults);
                setMessages([]);
                setInput("");
                setError("");
              }}
            >
              Leave session
            </button>
          </aside>
          <section>
            <h2>Let’s find your meal.</h2>
            <p>
              Search the supplied menus or ask Genie. You’ll review your cart before placing an order.
            </p>
            <Restaurants api={api} send={send} busy={busy} cart={cart} city={p.city} budget={p.budget}/>
            <div className="quickChoices" aria-label="Quick requests">{[
              "My usual",
              "Suggest for now",
              "Browse menu",
              "Suggest rice",
              "Show me desserts",
              "Spicy food under 300",
              "Masala dosa",
              "Jain lunch",
              "View cart",
              "Preview order",
              "Track order",
              "Cancel order",
            ].map((x) => (
              <button key={x} disabled={busy} onClick={() => send(x)}>
                {x}
              </button>
            ))}

            </div>
            <Group api={api} cart={cart}/>
            {messages.map((m, i) => {
              const c = m.cart || m.order;
              return (
                <article key={i} className={m.mine ? "mine" : ""}>
                  {!!m.calls?.length && (
                    <details>
                      <summary>{m.calls.length} tool calls</summary>
                      {m.calls.map((x, j) => (
                        <div key={j}>
                          {x.tool} {Object.values(x.args).join(" ")}
                        </div>
                      ))}
                    </details>
                  )}
                  {c && (
                    <div>
                      {c.items.map((d) => (
                        <div key={d.id}>
                          <strong>
                            {d.quantity} × {d.name}
                          </strong>
                          <p>
                            {d.restaurant} · ₹{d.price} each · {d.veg_type} ·
                            Spice {d.spice_level}/5
                            <br />
                            Listed allergens —{" "}
                            {d.allergens.join(", ") || "none"}
                          </p>
                        </div>
                      ))}
                      <b>
                        ₹{c.total} · {c.eta} min
                      </b>
                      <p>
                        {c.address}, {c.city}
                      </p>
                    </div>
                  )}
                  {m.order && <p>Order {m.order.order_id}</p>}
                  {m.message}
                  {m.calls?.some(call=>call.tool==="match_menu_spelling") && <p>Matched a similar spelling. Check the dish before choosing.</p>}
                  {m.browse && i===messages.length-1 && messages[i-1]?.mine && <SmartSearch api={api} send={send} busy={busy} request={messages[i-1].message}/>}
                  {m.browse && i===messages.length-1 && <div><button type="button" disabled={busy} onClick={()=>send("Browse menu")}>Browse matching dishes</button></div>}
                  {m.options?.map((o,j)=><div className="choice" key={o.id}>

                    <strong>{!o.quantities && <>{o.quantity} × </>}{o.ids?.length>1?"("+o.name+")":o.name} · ₹{o.total}</strong>
                    <p>{o.restaurant} · {o.diet} {o.eta && <>· {o.eta} min · ★ {o.rating}</>}<br/>Listed allergens — {o.allergens.join(", ") || "none"}</p>
                    {i===messages.length-1 && <button disabled={busy} onClick={()=>send("Option "+(j+1))}>Preview option {j+1}</button>}
                  </div>)}
                  {i===messages.length-1 && m.more && <button className="on" disabled={busy} onClick={()=>send("Show more")}>Show more ↓</button>}
                  {i === messages.length - 1 && m.cart && (
                    <div>
                      <button
                        disabled={busy}
                        className="on"
                        onClick={() => send("Confirm")}
                      >
                        {c.stage === 2 ? "Confirm again" : c.total > 2000 ? "Confirm total" : "Confirm & place order"} ₹{c.total}
                      </button>
                      <button disabled={busy} onClick={() => send("Clear")}>
                        Clear cart
                      </button>
                    </div>
                  )}
                  {i === messages.length - 1 &&
                    ["PLACED","ACCEPTED"].includes(m.order?.status) && (
                      <button
                        disabled={busy}
                        onClick={() => send("Cancel order")}
                      >
                        Cancel order
                      </button>
                    )}
                </article>
              );
            })}
            {busy && <p>{partial || trace.at(-1)?.tool || "Checking your request"}…</p>}
            {error && <p role="alert">{error}</p>}
            <div ref={end} />
            <Voice messages={messages}/>
            <Composer input={input} setInput={setInput} busy={busy} send={send} token={key}/>
          </section>
        </main>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
