// Load home on first load
  navigateTo("home");
  
  let webcamStream = null;

  function startWebcam() {
    const video = document.getElementById("webcam");
    const placeholder = document.getElementById("placeholder");
  
    if (navigator.mediaDevices.getUserMedia) {
      navigator.mediaDevices.getUserMedia({ video: true })
        .then((stream) => {
          webcamStream = stream;
          video.srcObject = stream;
          video.style.display = "block";
          placeholder.style.display = "none";
        })
        .catch((err) => {
          console.error("Error accessing webcam:", err);
          placeholder.textContent = "Webcam access denied or not available.";
          placeholder.style.color = "red";
        });
    } else {
      placeholder.textContent = "getUserMedia not supported in this browser.";
      placeholder.style.color = "red";
    }
  }
  
  function stopWebcam() {
    const video = document.getElementById("webcam");
    const placeholder = document.getElementById("placeholder");
  
    if (webcamStream) {
      webcamStream.getTracks().forEach(track => track.stop());
      webcamStream = null;
    }
  
    video.style.display = "none";
    video.srcObject = null;
    placeholder.style.display = "block";
    placeholder.textContent = "Camera is off";
    placeholder.style.color = "#2563eb";
  }
  
function startSpeech(){

const recognition = new webkitSpeechRecognition();

recognition.lang = "auto";
recognition.continuous = false;

recognition.onresult = function(event){

document.getElementById("speechText").value =
event.results[0][0].transcript;

}

recognition.start();

}