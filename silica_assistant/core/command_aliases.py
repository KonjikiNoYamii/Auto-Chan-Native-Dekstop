"""
CommandAliases - Maps natural language phrases to command keys.
Ported from Kotlin com.silica.assistant.core.CommandAliases
"""


class CommandAliases:
    """Dictionary mapping command keys to lists of alias phrases."""

    aliases: dict[str, list[str]] = {
        "open_spotify": [
            "open_spotify", "spotify", "buka spotify", "putar lagu",
            "play lagu", "memutar musik", "memutar lagu", "putarkan musik",
            "putarkan lagu", "dengarkan musik", "dengerin musik", "dengerin lagu"
        ],
        "open_youtube": [
            "open_youtube", "youtube", "buka youtube", "video", "open youtube"
        ],
        "open_browser": [
            "open_browser", "browser", "chrome", "buka browser", "internet"
        ],
        "open_settings": [
            "open_settings", "settings", "pengaturan", "buka pengaturan"
        ],
        "start_overlay": [
            "start_overlay", "overlay", "waifu", "start overlay"
        ],
        "media_play_pause": [
            "musik", "play musik", "pause musik", "play music", "pause music",
            "putar musik", "nyalakan musik", "nyalain musik", "mainkan musik",
            "diputar", "hentikan musik", "lanjutkan musik", "resume music"
        ],
        "media_next": [
            "lagu berikutnya", "next song", "next music", "musik selanjutnya", "skip lagu"
        ],
        "media_previous": [
            "lagu sebelumnya", "previous song", "musik sebelumnya"
        ],
        "volume_up": [
            "naikkan volume", "volume naik", "suara lebih keras"
        ],
        "volume_down": [
            "turunkan volume", "kecilkan volume", "volume turun", "pelankan suara"
        ],
        "mute_volume": [
            "mute", "matikan suara", "diamkan hp"
        ],
        "max_volume": [
            "volume maksimal", "full volume", "suara maksimal"
        ],
        "brightness_up": [
            "brightness naik", "cerahkan layar", "tambah brightness"
        ],
        "brightness_down": [
            "brightness turun", "gelapkan layar", "kurangi brightness"
        ],
        "brightness_max": [
            "brightness maksimal", "layar paling terang"
        ],
        "brightness_min": [
            "brightness minimum", "layar paling redup"
        ],
        "open_app": [
            "buka aplikasi", "buka app", "jalankan aplikasi"
        ],
        "stop_overlay": [
            "stop_overlay", "close overlay", "tutup overlay",
            "matikan overlay", "stop waifu", "sembunyikan waifu"
        ],
        "chat": [
            "chat", "chat ai", "buka chat", "ai chat", "tanya ai", "tanya"
        ],
        "game_mode": [
            "mode game", "game mode", "aktifkan mode game", "nyalakan mode game"
        ],
        "stop_game_mode": [
            "keluar mode game", "nonaktifkan mode game",
            "matikan mode game", "stop game mode"
        ],
        "set_game_mode_app": [
            "ini game mode ku", "set game mode", "atur game mode", "daftarkan game mode"
        ],
        "clear_game_mode_app": [
            "hapus game mode", "reset game mode", "clear game mode"
        ],
        "screen_info": [
            "ini apa", "apa ini", "deskripsi layar", "deskripsikan layar",
            "layar", "screen info", "lihat layar", "lagi ngapain"
        ],
        "click_element": [
            "klik", "tekan", "tap"
        ],
        "scroll_down": [
            "scroll ke bawah", "scroll down", "gulir ke bawah", "geser ke bawah"
        ],
        "scroll_up": [
            "scroll ke atas", "scroll up", "gulir ke atas", "geser ke atas"
        ],
        "go_back": [
            "kembali", "back", "mundur", "keluar"
        ],
        "game_comment": [
            "komentar", "comment", "komen", "komentari", "komentarin",
            "komentari game", "komentarin game", "komen game",
            "what do you think", "apa pendapatmu"
        ],
        "open_debug": [
            "debug", "debug ai", "buka debug", "lihat debug", "log komentar"
        ],
        "ai_task": [
            "ai task", "kerjakan", "lakukan", "eksekusi", "buat",
            "buatkan program", "buatkan script", "buatkan kode",
            "buatkan aplikasi", "buatkan file", "tuliskan program", "tuliskan script"
        ],
        "ai_task_typing": [
            "ketik", "tulis", "mode ketik", "mode tulis", "mode teks",
            "ketik perintah", "tulis perintah", "masukkan teks",
            "teks mode", "input teks", "input perintah"
        ],
        "click_region": [
            "klik pojok kiri", "klik pojok kanan", "klik kiri atas",
            "klik kanan atas", "klik kiri bawah", "klik kanan bawah",
            "klik tengah", "klik kiri", "klik kanan", "klik atas", "klik bawah",
            "tap pojok", "tap tengah"
        ],
        "swipe_direction": [
            "geser ke kiri", "geser ke kanan", "geser ke atas", "geser ke bawah",
            "slide left", "slide right", "slide up", "slide down",
            "swipe left", "swipe right", "swipe up", "swipe down"
        ],
        "type_text": [
            "ketik teks", "tulis teks", "type teks", "ketikkan", "tuliskan teks"
        ],
        "type_into": [
            "isi", "isi field", "ketik di", "tulis di"
        ],
        "long_press": [
            "tekan lama", "long press", "tahan"
        ],
        "wait_for_text": [
            "tunggu teks", "wait for", "tunggu", "cari teks"
        ],
    }
