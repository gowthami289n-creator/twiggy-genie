import React,{useState,useRef} from "react"

export function Restaurants({api,send,busy,cart,city,budget}){
  const panel=useRef(null)
  const [rows,setRows]=useState(null),[menu,setMenu]=useState(null)
  const [loading,setLoading]=useState(false),[error,setError]=useState("")
  const [filters,setFilters]=useState({})
  async function get(path,update){
    setLoading(true)
    setError("")
    try{update(await (await api(path,undefined,undefined,"GET")).json())}
    catch(e){setError(e.message)}
    finally{setLoading(false)}
  }
  function search(event){
    event.preventDefault()
    const params=new URLSearchParams()
    for(const [k,v] of new FormData(event.currentTarget)) if(v.trim()) params.set(k,v.trim())
    setFilters(Object.fromEntries(params))
    setRows(null)
    get("restaurants?"+params,r=>setRows(r.restaurants))
  }
  const dishes=menu?.dishes.filter(d=>(!filters.max_price||d.price<=+filters.max_price)&&(!filters.max_eta||d.eta<=+filters.max_eta)&&(!filters.veg||d.veg_type==="veg"))
  const conflict=cart?.items.length>0 && cart.items[0].restaurant_id!==menu?.restaurant.id
  return <details ref={panel} className="directory">
    <summary>Search restaurants in {city}</summary>
    <form hidden={!!menu} onSubmit={search}>
      <label>Restaurant name<input name="query" placeholder="All open restaurants"/></label>
      <label>Cuisine<input name="cuisine" placeholder="Any cuisine"/></label>
      <label>Max price (₹)<input name="max_price" type="number" min="1"/></label>
      <label>Max ETA (min)<input name="max_eta" type="number" min="1"/></label>
      <label>Min rating<input name="min_rating" type="number" min="0" max="5" step="0.1"/></label>
      <label><input type="checkbox" name="veg" value="true"/> Veg only</label>
      <button disabled={loading}>Search restaurants</button>
    </form>
    {loading&&<p role="status">Loading…</p>}
    {error&&<p role="alert">{error}</p>}
    <div className="menulist">
    {!menu&&rows?.length===0&&<p>No open restaurant matches these filters and your profile.</p>}
    {!menu&&rows?.map(r=><article key={r.id}><strong>{r.name}</strong> · {r.cuisine} · ★ {r.rating}
      <br/><button disabled={loading} onClick={()=>get("restaurants/"+r.id+"/menu",setMenu)}>Get menu</button></article>)}
    {menu&&<><button onClick={()=>setMenu(null)}>← Restaurants</button>
      <h3>{menu.restaurant.name}</h3>
      {conflict&&<p>Clear your current cart before switching restaurants.</p>}
      {!dishes.length&&<p>No matching dishes within your filters.</p>}
      {dishes.map(d=><article key={d.id}><strong>{d.name} · ₹{d.price}</strong>
        <br/>{d.veg_type} · {d.eta} min · Listed allergens — {d.allergens.join(", ")||"none"}
        <br/><button disabled={busy||loading||conflict||!cart||cart.total+d.price>budget} onClick={()=>{panel.current.open=false;send("add "+d.id)}}>{cart && cart.total+d.price>budget?"Over budget":"Add to cart"}</button></article>)}</>}
    </div>
  </details>
}
