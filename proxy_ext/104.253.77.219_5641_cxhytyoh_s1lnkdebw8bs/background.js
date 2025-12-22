
var config = {
  mode: "fixed_servers",
  rules: {
    singleProxy: {
      scheme: "http",
      host: "104.253.77.219",
      port: parseInt(5641)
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
