const video = document.getElementById("camera");

if(video){
navigator.mediaDevices.getUserMedia({video:true})
.then(stream=>{
video.srcObject = stream;
})
.catch(err=>{
console.log("Camera access denied");
});
}

function playAudio(text){

let speech = new SpeechSynthesisUtterance(text);
speech.lang = "en-US";

speechSynthesis.speak(speech);

}