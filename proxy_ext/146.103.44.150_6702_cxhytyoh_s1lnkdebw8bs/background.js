
var config = {
  mode: "fixed_servers",
  rules: {
    singleProxy: {
      scheme: "http",
      host: "146.103.44.150",
      port: parseInt(6702)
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
