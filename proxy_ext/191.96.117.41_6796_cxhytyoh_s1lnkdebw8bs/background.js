
var config = {
  mode: "fixed_servers",
  rules: {
    singleProxy: {
      scheme: "http",
      host: "191.96.117.41",
      port: parseInt(6796)
    }
  }
};
chrome.proxy.settings.set({value: config, scope: "regular"}, function() {});

chrome.webRequest.onAuthRequired.addListener(
  function(details) {
    return {
      authCredentials: {
        username: "cxhytyoh",
        password: "s1lnkdebw8bs"
      }
    };
  },
  {urls: ["<all_urls>"]},
  ["blocking"]
);
