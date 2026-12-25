const weatherForm=document.getElementById("weather-form");
if(weatherForm){weatherForm.addEventListener("submit",async e=>{e.preventDefault();const city=document.getElementById("city").value.trim();const out=document.getElementById("weather-result");out.innerHTML="<p>Loading weather…</p>";try{const r=await fetch(`/api/weather?city=${encodeURIComponent(city)}`);const d=await r.json();if(!r.ok)throw new Error(d.error||"Unable to get weather");out.innerHTML=`<div class="weather-card"><h2>${d.city}, ${d.country}</h2><p class="temp">${d.temperature}°C</p><h3>${d.condition}</h3><p>Feels like: ${d.feels_like}°C · Humidity: ${d.humidity}% · Wind: ${d.wind} m/s</p><img alt="Weather icon" src="https://openweathermap.org/img/wn/${d.icon}@2x.png"></div>`;}catch(err){out.innerHTML=`<p class="flash danger">${err.message}</p>`;}});}
function editVeg(id,en,kn,price,unit,url){document.getElementById("veg-id").value=id;document.getElementById("veg-en").value=en;document.getElementById("veg-kn").value=kn;document.getElementById("veg-price").value=price;document.getElementById("veg-unit").value=unit;document.getElementById("veg-url").value=url;document.getElementById("veg-en").scrollIntoView({behavior:"smooth"});}
function clearVeg(){["veg-id","veg-en","veg-kn","veg-price","veg-url"].forEach(id=>document.getElementById(id).value="");document.getElementById("veg-unit").value="kg";}
function editFert(id,name,price,desc,unit,url){document.getElementById("fert-id").value=id;document.getElementById("fert-name").value=name;document.getElementById("fert-price").value=price;document.getElementById("fert-desc").value=desc;document.getElementById("fert-unit").value=unit;document.getElementById("fert-url").value=url;document.getElementById("fert-name").scrollIntoView({behavior:"smooth"});}
function clearFert(){["fert-id","fert-name","fert-price","fert-desc","fert-url"].forEach(id=>document.getElementById(id).value="");document.getElementById("fert-unit").value="bag";}
function editVeg(id,en,kn,wholesale,retail,category,photoTerm,url,unit){document.getElementById("veg-id").value=id;document.getElementById("veg-en").value=en;document.getElementById("veg-kn").value=kn;document.getElementById("veg-wholesale").value=wholesale;document.getElementById("veg-retail").value=retail;document.getElementById("veg-category").value=category;document.getElementById("veg-photo-term").value=photoTerm;document.getElementById("veg-url").value=url;document.getElementById("veg-unit").value=unit;document.getElementById("veg-en").scrollIntoView({behavior:"smooth"});}
function clearVeg(){["veg-id","veg-en","veg-kn","veg-wholesale","veg-retail","veg-category","veg-photo-term","veg-url"].forEach(id=>document.getElementById(id).value="");document.getElementById("veg-unit").value="kg";}


// Admin farmer editing helpers.
function editFarmer(id,name,mobile,email){
  document.getElementById("farmer-id").value=id;
  document.getElementById("farmer-name").value=name;
  document.getElementById("farmer-mobile").value=mobile;
  document.getElementById("farmer-email").value=email;
  document.getElementById("farmer-edit-form").scrollIntoView({behavior:"smooth",block:"center"});
}
function clearFarmerEdit(){["farmer-id","farmer-name","farmer-mobile","farmer-email"].forEach(id=>document.getElementById(id).value="");}

// Simple site-wide English/Kannada language switch. The selection is kept in this browser.
const translations={
  "Dashboard":"ಡ್ಯಾಶ್‌ಬೋರ್ಡ್","Vegetables":"ತರಕಾರಿಗಳು","Fertilizers":"ರಸಗೊಬ್ಬರಗಳು","Weather":"ಹವಾಮಾನ","AI Doctor":"AI ಸಸ್ಯ ವೈದ್ಯ","Admin":"ನಿರ್ವಾಹಕ","Logout":"ಲಾಗ್ ಔಟ್","Register":"ನೋಂದಣಿ","Farmer Login":"ರೈತರ ಲಾಗಿನ್","Admin Login":"ನಿರ್ವಾಹಕ ಲಾಗಿನ್",
  "Admin Dashboard":"ನಿರ್ವಾಹಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್","Manage vegetable and fertilizer details. Image fields accept direct image URLs.":"ತರಕಾರಿ ಮತ್ತು ರಸಗೊಬ್ಬರ ವಿವರಗಳನ್ನು ನಿರ್ವಹಿಸಿ. ಚಿತ್ರಗಳಿಗಾಗಿ ನೇರ ಚಿತ್ರ URL ಬಳಸಿ.",
  "Add / Update Vegetable":"ತರಕಾರಿ ಸೇರಿಸಿ / ನವೀಕರಿಸಿ","English name":"ಇಂಗ್ಲಿಷ್ ಹೆಸರು","Kannada name":"ಕನ್ನಡ ಹೆಸರು","Wholesale rate (example: ₹56 / kg)":"ಸಗಟು ದರ (ಉದಾಹರಣೆ: ₹56 / ಕೆಜಿ)","Retail rate (example: ₹62 – ₹73 / kg)":"ಚಿಲ್ಲರೆ ದರ (ಉದಾಹರಣೆ: ₹62 – ₹73 / ಕೆಜಿ)","Category":"ವರ್ಗ","Photo search term (optional)":"ಚಿತ್ರ ಹುಡುಕುವ ಪದ (ಐಚ್ಛಿಕ)","Direct image URL":"ನೇರ ಚಿತ್ರ URL","Unit":"ಘಟಕ","Save Vegetable":"ತರಕಾರಿ ಉಳಿಸಿ","Clear":"ತೆರವು","Existing Vegetables":"ಲಭ್ಯವಿರುವ ತರಕಾರಿಗಳು","Name":"ಹೆಸರು","Kannada":"ಕನ್ನಡ","Wholesale":"ಸಗಟು","Retail":"ಚಿಲ್ಲರೆ","Actions":"ಕ್ರಮಗಳು","Edit":"ತಿದ್ದು","Delete":"ಅಳಿಸಿ",
  "Add / Update Fertilizer":"ರಸಗೊಬ್ಬರ ಸೇರಿಸಿ / ನವೀಕರಿಸಿ","Price (₹)":"ಬೆಲೆ (₹)","Description":"ವಿವರಣೆ","Save Fertilizer":"ರಸಗೊಬ್ಬರ ಉಳಿಸಿ","Existing Fertilizers":"ಲಭ್ಯವಿರುವ ರಸಗೊಬ್ಬರಗಳು","Registered Farmers":"ನೋಂದಾಯಿತ ರೈತರು","Mobile":"ಮೊಬೈಲ್","Email":"ಇಮೇಲ್","Action":"ಕ್ರಮ","Home Page Farmer Background Photo":"ಮುಖಪುಟದ ರೈತರ ಹಿನ್ನೆಲೆ ಚಿತ್ರ","Change the large farmer photo shown on the AgriSmart home page. Paste a direct image URL (JPG, PNG or WebP).":"AgriSmart ಮುಖಪುಟದಲ್ಲಿ ಕಾಣುವ ರೈತರ ಚಿತ್ರವನ್ನು ಬದಲಾಯಿಸಿ. ನೇರ ಚಿತ್ರ URL ಅಂಟಿಸಿ (JPG, PNG ಅಥವಾ WebP).","Farmer photo URL":"ರೈತರ ಚಿತ್ರ URL","Update Home Background":"ಮುಖಪುಟದ ಹಿನ್ನೆಲೆ ನವೀಕರಿಸಿ","Admin Dashboard Background Photo":"ನಿರ್ವಾಹಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ಹಿನ್ನೆಲೆ ಚಿತ್ರ","Change the background image behind the Admin Dashboard. Use a direct JPG, PNG or WebP image URL.":"ನಿರ್ವಾಹಕ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್‌ನ ಹಿನ್ನೆಲೆ ಚಿತ್ರ ಬದಲಾಯಿಸಿ. ನೇರ JPG, PNG ಅಥವಾ WebP URL ಬಳಸಿ.","Admin background photo URL":"ನಿರ್ವಾಹಕ ಹಿನ್ನೆಲೆ ಚಿತ್ರ URL","Update Admin Background":"ನಿರ್ವಾಹಕ ಹಿನ್ನೆಲೆ ನವೀಕರಿಸಿ",
  "AgriSmart · Smart Agriculture Management System":"AgriSmart · ಸ್ಮಾರ್ಟ್ ಕೃಷಿ ನಿರ್ವಹಣಾ ವ್ಯವಸ್ಥೆ"
};
function applyLanguage(lang){

  document.documentElement.lang=lang==="kn"?"kn":"en";
  localStorage.setItem(
    "agrismart-language",
    lang === "kn" ? "kn" : "en"
);
  // Translate dashboard cards and other bilingual elements
document.querySelectorAll('[data-en][data-kn]:not(.agri-v-card)').forEach(function(element) {

    element.textContent = lang === "kn"
        ? element.getAttribute("data-kn")
        : element.getAttribute("data-en");

});
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;
  while(node=walker.nextNode()){const raw=node.nodeValue;const key=raw.trim();if(!key)continue;
    if(lang==="kn" && translations[key]) node.nodeValue=raw.replace(key,translations[key]);
    else if(lang==="en"){const reverse=Object.entries(translations).find(([,kn])=>kn===key);if(reverse)node.nodeValue=raw.replace(key,reverse[0]);}
  }
  const btn=document.getElementById("language-toggle");if(btn)btn.textContent=lang==="kn"?"English":"ಕನ್ನಡ";
  document.body.dataset.language=lang;
}
function toggleLanguage() {
    const current =
        localStorage.getItem("agrismart-language") || "en";

    const next = current === "kn" ? "en" : "kn";

    localStorage.setItem("agrismart-language", next);

    location.reload();
}
// HIDE OLD HEADER AND FOOTER
document.addEventListener("DOMContentLoaded", function () {

    const path = window.location.pathname;

    const authPages = [
        "/forgot-password",
        "/reset-password",
        "/register"
    ];

    if (authPages.includes(path)) {

        document.body.classList.add("auth-page");

        const nav = document.querySelector("nav.nav");
        const footer = document.querySelector("body > footer");

        if (nav) nav.style.display = "none";
        if (footer) footer.style.display = "none";

        const main = document.querySelector("main.container");

        if (main) {
            main.style.width = "100%";
            main.style.maxWidth = "100%";
            main.style.margin = "0";
            main.style.padding = "0";
        }
    }
});