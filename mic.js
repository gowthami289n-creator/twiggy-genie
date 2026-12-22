class Capture extends AudioWorkletProcessor {
  constructor(){super();this.buffer=new Float32Array(1024);this.n=0}
  process(inputs){
    const channel=inputs[0]?.[0]
    if(channel)for(const sample of channel){
      this.buffer[this.n++]=sample
      if(this.n===1024){this.port.postMessage(this.buffer);this.n=0}
    }
    return true
  }
}
registerProcessor("twiggy-capture",Capture)
