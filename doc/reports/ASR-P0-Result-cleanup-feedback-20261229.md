# OSE input result cleanup feedback (2026-12-29)
The final recognition event can arrive while the worker is still releasing the
current capture/session resources. Before this update Tk displayed “final”
with Start and Copy disabled, without telling the user why.
A real Tk fixture with controlled cleanup reproduced the missing explanation.
The GUI now keeps the final text visible, indicates the short cleanup state,
and reverts to the original final/fallback wording when the worker exits.
Existing Start, Copy, Edit and Restore safety conditions are unchanged.
No new recognition work, microphone, clipboard or extra model loading.
Actual 51 existing/new unit/Tk tests passed (23.555s), focused copy suite
rerun passed on final wording. No claim about real microphone speed or audio
quality; those remain separate user hardware acceptance.