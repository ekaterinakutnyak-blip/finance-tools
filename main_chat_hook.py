
# --- Курилка (дописано 11.12.2026) ---------------------------------------
# Подключаем осторожно: если chat.py сломается, API должен продолжать
# работать. На нём висят оплата, выдача токенов и доступ к PRO-страницам.
try:
    from chat import router as chat_router
    app.include_router(chat_router)
except Exception as _chat_err:
    logger.exception("Курилка не подключилась: %s", _chat_err)
