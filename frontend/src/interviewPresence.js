export function createInterviewPresenceHandler(onLeave, onReturn) {
  let away = false;
  return (isHidden) => {
    if (typeof isHidden !== "boolean" || isHidden === away) return;
    away = isHidden;
    (away ? onLeave : onReturn)();
  };
}
