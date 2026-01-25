"""
Historical Data Loader - загрузка исторических данных с Bybit API v5
"""

import asyncio
import httpx
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Any

logger = logging.getLogger(__name__)


class HistoricalDataLoader:
    """
    Загрузчик исторических данных с Bybit API v5
    
    Сохраняет данные в JSON файлы: data/{SYMBOL}_{YEAR}_{TIMEFRAME}.json
    """
    
    BASE_URL = "https://api.bybit.com/v5/market/kline"
    
    # Маппинг интервалов
    INTERVALS = {
        "5m": "5",
        "15m": "15",
        "1h": "60",
        "4h": "240",
        "1d": "D"
    }
    
    # Минут в каждом интервале (для расчёта количества свечей)
    INTERVAL_MINUTES = {
        "5m": 5,
        "15m": 15,
        "1h": 60,
        "4h": 240,
        "1d": 1440
    }
    
    def __init__(self, data_dir: str = "data"):
        """
        Args:
            data_dir: Директория для сохранения данных
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.rate_limit_delay = 0.1  # 100ms между запросами
    
    async def get_klines(
        self,
        symbol: str,
        interval: str,
        start_date: datetime,
        end_date: datetime,
        progress_callback: Optional[callable] = None
    ) -> List[Dict[str, Any]]:
        """
        Получить свечи с Bybit API
        
        Args:
            symbol: Символ (BTC, ETH, etc.)
            interval: Интервал (5m, 15m, 1h, 4h, 1d)
            start_date: Начальная дата
            end_date: Конечная дата
            progress_callback: Callback для отображения прогресса
            
        Returns:
            Список свечей
        """
        if interval not in self.INTERVALS:
            raise ValueError(f"Неподдерживаемый интервал: {interval}. Допустимые: {list(self.INTERVALS.keys())}")
        
        bybit_interval = self.INTERVALS[interval]
        full_symbol = f"{symbol.upper()}USDT"
        
        all_klines = []
        current_start = start_date
        
        # Bybit API ограничение: 1000 свечей за запрос
        max_candles = 1000
        interval_minutes = self.INTERVAL_MINUTES[interval]
        chunk_duration = timedelta(minutes=interval_minutes * max_candles)
        
        total_chunks = int((end_date - start_date) / chunk_duration) + 1
        current_chunk = 0
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            while current_start < end_date:
                current_chunk += 1
                chunk_end = min(current_start + chunk_duration, end_date)
                
                # Конвертируем в timestamp (миллисекунды)
                start_ts = int(current_start.timestamp() * 1000)
                end_ts = int(chunk_end.timestamp() * 1000)
                
                params = {
                    "category": "spot",
                    "symbol": full_symbol,
                    "interval": bybit_interval,
                    "start": start_ts,
                    "end": end_ts,
                    "limit": max_candles
                }
                
                try:
                    response = await client.get(self.BASE_URL, params=params)
                    data = response.json()
                    
                    if data.get("retCode") != 0:
                        logger.error(f"Bybit API error: {data.get('retMsg')}")
                        break
                    
                    klines = data.get("result", {}).get("list", [])
                    
                    if not klines:
                        logger.debug(f"Нет данных для {full_symbol} {current_start}")
                        current_start = chunk_end
                        continue
                    
                    # Bybit возвращает в обратном порядке (новые сначала)
                    klines.reverse()
                    
                    # Преобразуем в удобный формат
                    for k in klines:
                        # [timestamp, open, high, low, close, volume, turnover]
                        all_klines.append({
                            "timestamp": int(k[0]),
                            "datetime": datetime.fromtimestamp(int(k[0]) / 1000).isoformat(),
                            "open": float(k[1]),
                            "high": float(k[2]),
                            "low": float(k[3]),
                            "close": float(k[4]),
                            "volume": float(k[5]),
                            "turnover": float(k[6]) if len(k) > 6 else 0
                        })
                    
                    if progress_callback:
                        progress_callback(current_chunk, total_chunks, len(all_klines))
                    
                except httpx.TimeoutException:
                    logger.warning(f"Timeout при загрузке {full_symbol}, повторяю...")
                    await asyncio.sleep(1)
                    continue
                except Exception as e:
                    logger.error(f"Ошибка при загрузке данных: {e}")
                    break
                
                current_start = chunk_end
                await asyncio.sleep(self.rate_limit_delay)
        
        # Убираем дубликаты по timestamp
        seen = set()
        unique_klines = []
        for k in all_klines:
            if k["timestamp"] not in seen:
                seen.add(k["timestamp"])
                unique_klines.append(k)
        
        # Сортируем по времени
        unique_klines.sort(key=lambda x: x["timestamp"])
        
        logger.info(f"✅ Загружено {len(unique_klines)} свечей {symbol} {interval}")
        return unique_klines
    
    async def download_year(
        self,
        symbol: str,
        year: int,
        interval: str = "5m",
        force: bool = False
    ) -> str:
        """
        Скачать данные за год
        
        Args:
            symbol: Символ
            year: Год
            interval: Интервал
            force: Перезаписать если файл существует
            
        Returns:
            Путь к сохранённому файлу
        """
        filename = f"{symbol.upper()}_{year}_{interval}.json"
        filepath = self.data_dir / filename
        
        if filepath.exists() and not force:
            logger.info(f"📁 Файл {filename} уже существует")
            return str(filepath)
        
        start_date = datetime(year, 1, 1)
        end_date = datetime(year, 12, 31, 23, 59, 59)
        
        # Если текущий год - качаем до сегодня
        now = datetime.now()
        if year == now.year:
            end_date = now
        
        print(f"📥 Загрузка данных {symbol} за {year} ({interval})...")
        
        def progress(chunk, total, candles):
            pct = (chunk / total) * 100
            print(f"\r   Прогресс: {pct:.1f}% | Свечей: {candles}", end="", flush=True)
        
        klines = await self.get_klines(symbol, interval, start_date, end_date, progress)
        print()  # Новая строка после прогресса
        
        if not klines:
            logger.warning(f"⚠️ Не удалось загрузить данные для {symbol} {year}")
            return ""
        
        # Сохраняем в JSON
        data = {
            "symbol": symbol.upper(),
            "year": year,
            "interval": interval,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_candles": len(klines),
            "downloaded_at": datetime.now().isoformat(),
            "klines": klines
        }
        
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        
        print(f"✅ Сохранено: {filename} ({len(klines)} свечей)")
        return str(filepath)
    
    async def download_multi_timeframe(
        self,
        symbol: str,
        year: int,
        intervals: List[str] = None,
        force: bool = False
    ) -> Dict[str, str]:
        """
        Скачать данные для нескольких таймфреймов
        
        Args:
            symbol: Символ
            year: Год
            intervals: Список интервалов (по умолчанию все)
            force: Перезаписать
            
        Returns:
            Dict с путями к файлам
        """
        if intervals is None:
            intervals = ["5m", "1h", "4h", "1d"]
        
        results = {}
        for interval in intervals:
            filepath = await self.download_year(symbol, year, interval, force)
            results[interval] = filepath
            await asyncio.sleep(1)  # Пауза между таймфреймами
        
        return results
    
    def load_data(self, symbol: str, year: int, interval: str = "5m") -> Optional[Dict]:
        """
        Загрузить данные из файла
        
        Args:
            symbol: Символ
            year: Год
            interval: Интервал
            
        Returns:
            Данные или None
        """
        filename = f"{symbol.upper()}_{year}_{interval}.json"
        filepath = self.data_dir / filename
        
        if not filepath.exists():
            logger.warning(f"Файл не найден: {filename}")
            return None
        
        with open(filepath, "r") as f:
            return json.load(f)
    
    def get_available_files(self) -> List[Dict]:
        """
        Получить список доступных файлов данных
        
        Returns:
            Список с информацией о файлах
        """
        files = []
        for f in self.data_dir.glob("*.json"):
            if f.name == ".gitkeep":
                continue
            try:
                parts = f.stem.split("_")
                if len(parts) >= 3:
                    files.append({
                        "filename": f.name,
                        "symbol": parts[0],
                        "year": int(parts[1]),
                        "interval": parts[2],
                        "size_mb": f.stat().st_size / (1024 * 1024)
                    })
            except:
                pass
        return sorted(files, key=lambda x: (x["symbol"], x["year"]))


# Для тестирования
async def main():
    loader = HistoricalDataLoader()
    await loader.download_year("BTC", 2024, "1h")


if __name__ == "__main__":
    asyncio.run(main())
