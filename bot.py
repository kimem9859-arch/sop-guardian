import discord
import subprocess
import asyncio

TOKEN = '***'
ALLOWED_USER_ID = <디스코드 번호>
# [추가] 명령을 내릴 전용 채널의 ID (채널 우클릭 -> 채널 ID 복사)
TARGET_CHANNEL_ID = 1486761553083498549

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

@client.event
async def on_ready():
    print(f'--- 봇 로그인 성공: {client.user.name} ---')

@client.event
async def on_message(message):
    # 봇이 자기 자신의 메시지에 반응하지 않게 함 (무한 루프 방지)
    if message.author == client.user:
        return

    # 지정된 채널에서 온 메시지이거나, 봇을 멘션(@봇이름)했을 때만 작동
    is_target_channel = message.channel.id == TARGET_CHANNEL_ID
    is_mentioned = client.user in message.mentions

    if is_target_channel or is_mentioned:
        # 본인 인증
        if message.author.id != ALLOWED_USER_ID:
            return

        try:
            prompt = message.content.replace(f'<@!{client.user.id}>', '').replace(f'<@{client.user.id}>', '').strip()
            if not prompt:
                return

            loop = asyncio.get_event_loop()
            process_future = loop.run_in_executor(
                None,
                lambda: subprocess.run(["/home/pi/.local/bin/claude", "-p", prompt], capture_output=True, text=True, timeout=120)
            )

            while not process_future.done():
                await message.channel.typing()
                await asyncio.sleep(8)

            process = await process_future
            result = process.stdout if process.stdout else process.stderr
            if len(result) > 1900:
                result = result[:1900] + "\n...(후략)..."

            await message.reply(f"```\n{result}\n```")
        except Exception as e:
            await message.reply(f"⚠️ 오류: {str(e)}")

client.run(TOKEN)
