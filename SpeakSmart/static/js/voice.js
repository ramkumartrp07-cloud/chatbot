window.SpeakSmartVoice={
 recognition:null,lastText:'',
 init(onResult,onStatus){
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SR){onStatus('Speech recognition is unavailable in this browser. You can continue by typing.');return false;}
  this.recognition=new SR();this.recognition.continuous=false;this.recognition.interimResults=true;this.recognition.lang='en-US';
  this.recognition.onresult=e=>{let text='';for(let i=e.resultIndex;i<e.results.length;i++)text+=e.results[i][0].transcript;if(text)onResult(text);};
  this.recognition.onerror=e=>onStatus('Voice error: '+e.error+'. You can type instead.');
  this.recognition.onend=()=>onStatus('Voice recognition ended.');
  return true;
 },
 start(){if(this.recognition)this.recognition.start();},
 speak(text){speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text);u.lang='en-US';u.rate=.9;speechSynthesis.speak(u);},
 stop(){speechSynthesis.cancel();}
};
