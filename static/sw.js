// Only shows reminders. Phones allow a page to show one this way, and not directly.
addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then((all) => (all[0] ? all[0].focus() : clients.openWindow("/"))));
});
