"""Lo que la ventana hace con la partida en marcha: rival de línea elegido o deducido, objetos desconocidos y avisos de compra y de objetivos. Es un trozo de `GUI` (usa `self`)."""
import avisos
import nucleo
import observador
import plan_partida



class PartidaVivaMixin:
    _opp_checked = False   # ya se ha contrastado el rival de línea con la partida en vivo

    _opp_choice = 0  # rival de línea elegido a mano (0 = el que se deduce solo)

    @property
    def opp_choice(self):
        return self._opp_choice

    @opp_choice.setter
    def opp_choice(self, v):
        """También se lo cuenta al motor (conf["_opp"], que no se guarda): las puntuaciones de la selección se calculan contra él."""
        self._opp_choice = v or 0
        self.conf["_opp"] = self._opp_choice

    def apply_opp(self, r):
        """Aplica a la selección actual el rival de línea elegido a mano; si ya no está entre los rivales, se descarta."""
        r.setdefault("lane_opp_auto", r.get("lane_opp") or 0)
        if self.opp_choice and r["mode"]["kind"] == "sr" and self.opp_choice in (r.get("enemies") or []):
            r["lane_opp"] = self.opp_choice
        else:
            if self.opp_choice and r["mode"]["kind"] == "sr" and r.get("enemies") is not None and self.opp_choice not in r["enemies"]:
                self.opp_choice = 0
            r["lane_opp"] = r["lane_opp_auto"]

    def set_opp(self, cid):
        """El jugador elige (o suelta, con 0) a mano su rival de línea: build, runas y guía se rehacen contra él, en la selección y en la partida."""
        self.opp_choice = cid or 0
        r, plan = self.ctx.get("r"), self.ctx.get("plan")
        if self.advisor == "select" and r:
            self.apply_opp(r)
            self.update_plan(r)
            self.cmds.put("recalc")   # el motor vuelve a puntuar contra este rival; lo nuevo llega en ~1 s y repinta la selección
        elif plan:
            plan_partida.con_rival_elegido(plan, self.opp_choice)
            plan_partida.guardar(plan)
        self.kit.anim = False
        if self.view == "game":
            self.game_view.sig = None
            self.game_view.refresh(self.make_ctx(), True)
        else:
            self.apply_page()

    def infer_lane_opp(self):
        """En las colas de grupos de 5 los rivales no traen línea: con sus perfiles se deduce cuál es tu rival directo (si aún no se sabía)."""
        r = self.ctx.get("r")
        try:
            import draft5
            if not r or not draft5.is_draft(r) or (r.get("lane_opp") and not r.get("lane_opp_guess")) or not r.get("role"):
                return
            roles = draft5.infer_roles(r["enemy_cells"], self.ctx["players"], self.champs)
            opp = next((e["champ"] for e in r["enemy_cells"] if roles.get(e["puuid"]) == r["role"] and e["champ"]), 0)
            if opp:
                r["lane_opp_auto"], r["lane_opp_guess"] = opp, False
                r["lane_opp"] = self.opp_choice or opp
                self.apply_page()
        except Exception:
            pass

    def live_augments(self, found):
        self.q.put(("live_aug", found))

    def note_unknown_items(self, snap):
        """Objetos de la partida que el catálogo no conoce (parche más nuevo que el guardado, mejoras de Ornn u otra variante): se anotan una vez en el registro
        para poder enseñar a la app a reconocerlos. Mientras tanto no cuentan para «siguiente objeto» ni para lo que llevan los rivales."""
        try:
            cat = self.kit.items
            if not cat:
                return
            seen = self.__dict__.setdefault("_unknown_seen", {*()})
            new = {i for p in snap.get("players", []) for i in p.get("items", []) if i and i not in cat and i not in seen}
            if new:
                seen |= new
                nucleo.diag("Objetos en la partida que no están en el catálogo: " + ", ".join(str(i) for i in sorted(new)) + f" (catálogo {len(cat)} objetos)")
        except Exception:
            nucleo.log_exc("Objetos desconocidos")

    def new_game_alerts(self):
        """Partida nueva: cada aviso (objetivos, objeto completado y compra) vuelve a poder sonar."""
        if getattr(self, "avisos", None) is None:
            self.avisos = avisos.Avisos()
        self.avisos.nueva()

    def game_alerts(self, snap):
        """Como mucho un sonido por lectura (ver `avisos.py`), con los avisos sonoros y el de cada tipo activados; se anota en el registro cuál sonó."""
        if not self.conf.get("beep", True):
            return
        try:
            import sounds
            activos = tuple(t for t, clave in (("baron", "alert_baron"), ("drake", "alert_drake"), ("grubs", "alert_grubs"), ("herald", "alert_herald"),
                                               ("done", "done_alert"), ("buy", "buy_alert")) if self.conf.get(clave, True))
            if not activos:
                return
            if getattr(self, "avisos", None) is None:
                self.new_game_alerts()
            compra = None
            if "buy" in activos:
                import ui_live
                hint = ui_live.buy_hint(self.kit, snap, self.ctx.get("plan"))   # la pieza que tiene campeones, objetos y ajustes (con la ventana daba error siempre)
                compra = (hint[1] if hint[2] else (hint[6] if len(hint) > 6 else 0) or None) if hint else None   # el objeto entero o, si no llega, la pieza que ya puedes pagar
            tipo = self.avisos.elegir(snap, getattr(self.kit, "items", None), compra, activos)
            if tipo:
                t = int((snap or {}).get("t", 0))
                nucleo.diag(f"Aviso sonoro: {avisos.NOMBRES[tipo]} (minuto {t // 60}:{t % 60:02d})")
                observador.aviso(avisos.NOMBRES[tipo], t)
                sounds.play_game(avisos.SONIDO[tipo], self.conf.get("volume", 0.7))
        except Exception:
            nucleo.log_exc("Avisos de la partida")

    def live(self, summary):
        """Resumen de la partida en vivo (live.summarize), leído por el motor cada ~10 s durante la partida."""
        self.q.put(("live", summary))
