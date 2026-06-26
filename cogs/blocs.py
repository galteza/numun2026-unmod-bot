import discord
from discord.ext import commands
import os
from supabase import create_client, Client
import traceback

from configs import GuildConfigs
cfg = GuildConfigs()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

def is_category_locked(category: discord.CategoryChannel, user: discord.Member) -> bool:
    """Helper to check if the committee category has been locked by the Chairs."""
    if not category:
        return False
    # If the user has a role that is explicitly denied 'send_messages' in this category, it's locked.
    for role in user.roles:
        if category.overwrites_for(role).send_messages is False:
            return True
    return False

# ---------------------------------------------------------
# 1. THE DISBAND BUTTON
# ---------------------------------------------------------
class BlocControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="⛔ Disband Bloc / 解散", style=discord.ButtonStyle.danger, custom_id="disband_bloc_btn")
    async def disband_bloc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        channel_id = str(interaction.channel.id)

        try:
            # 1. Fetch the bloc data first before changing anything
            response = supabase.table("mun_blocs").select("*").eq("channel_id", channel_id).execute()
            if not response.data:
                return await interaction.followup.send("❌ Error: Bloc not found in database. / エラー：データベースにブロックが見つかりません。", ephemeral=True)
            
            bloc_data = response.data[0]
            
            # Check permissions (Creator or Staff)
            is_staff = any(role.id == cfg.staff_id for role in interaction.user.roles)
            if str(interaction.user.id) != bloc_data["creator_id"] and not is_staff:
                return await interaction.followup.send("⚠️ Only the bloc creator or Staff can disband this bloc. / ブロックの作成者または運営（Staff）のみが解散できます。", ephemeral=True)

            # 2. DELETE THE DISCORD CHANNEL FIRST
            # If the bot lacks permissions, it will crash here BEFORE wiping your database data!
            target_channel = interaction.channel
            try:
                await target_channel.delete(reason=f"Bloc disbanded by {interaction.user.name}")
            except discord.Forbidden:
                return await interaction.followup.send("❌ Permission Error: The bot does not have 'Manage Channels' permission to delete this voice channel. Please check server settings! / 権限エラー：ボットにこのボイスチャンネルを削除する「チャンネルの管理」権限がありません。", ephemeral=True)

            # 3. Clean up the recruitment message from the join-hub
            try:
                rec_channel = interaction.guild.get_channel(int(bloc_data["rec_channel_id"]))
                if rec_channel:
                    rec_msg = await rec_channel.fetch_message(int(bloc_data["rec_msg_id"]))
                    await rec_msg.delete()
            except Exception as e:
                print(f"Notice: Could not delete recruitment message (might be already deleted): {e}")

            # 4. Finally, remove from Supabase once everything else is successfully wiped
            supabase.table("mun_blocs").delete().eq("channel_id", channel_id).execute()

        except Exception as e:
            print(f"🚨 DISBAND ERROR: {e}")
            traceback.print_exc()
            await interaction.followup.send("❌ Failed to complete disband execution due to an internal error. / 内部エラーにより解散処理を完了できませんでした。", ephemeral=True)

# ---------------------------------------------------------
# 2. THE JOIN/LEAVE BUTTONS
# ---------------------------------------------------------
class BlocJoinLeaveView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="👥 Join / 参加", style=discord.ButtonStyle.green, custom_id="join_bloc_btn")
    async def join_bloc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_join_leave(interaction, join=True)

    @discord.ui.button(label="🚪 Leave / 退出", style=discord.ButtonStyle.grey, custom_id="leave_bloc_btn")
    async def leave_bloc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_join_leave(interaction, join=False)

    async def process_join_leave(self, interaction: discord.Interaction, join: bool):
        await interaction.response.defer(ephemeral=True)
        
        # PREVENT JOINING/LEAVING IF CATEGORY IS LOCKED
        if is_category_locked(interaction.channel.category, interaction.user):
            return await interaction.followup.send("🛑 **Committee Locked / ロック中:** You cannot join or leave blocs during a lockdown. / 現在委員会がロックされているため、ブロックへの参加・退出はできません。", ephemeral=True)

        msg_id = str(interaction.message.id)

        try:
            response = supabase.table("mun_blocs").select("*").eq("rec_msg_id", msg_id).execute()
            if not response.data:
                return await interaction.followup.send("❌ This bloc has already been disbanded. / このブロックはすでに解散されています。", ephemeral=True)

            bloc_data = response.data[0]
            target_channel = interaction.guild.get_channel(int(bloc_data["channel_id"]))
            
            if not target_channel:
                return await interaction.followup.send("❌ Channel no longer exists. / チャンネルが既に存在しません。", ephemeral=True)

            if join:
                # Grant access to the Voice Channel and its Text Chat
                await target_channel.set_permissions(
                    interaction.user, 
                    view_channel=True, 
                    connect=True, 
                    speak=True, 
                    send_messages=True
                )
                await interaction.followup.send(f"✅ You joined {target_channel.mention}! / 参加しました！", ephemeral=True)
            else:
                if str(interaction.user.id) == bloc_data["creator_id"]:
                    return await interaction.followup.send("⚠️ You are the creator! Use the 'Disband' button inside the channel instead. / あなたは作成者です！チャンネル内の「Disband (解散)」ボタンを使用してください。", ephemeral=True)
                
                await target_channel.set_permissions(interaction.user, overwrite=None)
                
                # If they are currently in the Voice Call, disconnect them
                if interaction.user.voice and interaction.user.voice.channel == target_channel:
                    await interaction.user.move_to(None)
                    
                await interaction.followup.send("🚪 You have left the bloc. / ブロックから退出しました。", ephemeral=True)

        except Exception as e:
            print(f"🚨 JOIN/LEAVE ERROR: {e}")
            await interaction.followup.send("❌ A database error occurred. / データベースエラーが発生しました。", ephemeral=True)

# ---------------------------------------------------------
# 3. THE CREATION MODAL
# ---------------------------------------------------------
class CreateBlocModal(discord.ui.Modal, title="Form a New Voice Bloc / ブロック作成"):
    bloc_name = discord.ui.TextInput(
        label="Bloc Name / ブロック名", 
        placeholder="e.g., Green Energy Alliance", 
        max_length=50
    )
    bloc_desc = discord.ui.TextInput(
        label="Objective (Optional) / 目的 (任意)", 
        style=discord.TextStyle.paragraph, 
        placeholder="What is your stance? Who are you recruiting?", 
        required=False,
        max_length=250
    )

    def __init__(self, target_join_channel: discord.TextChannel):
        super().__init__()
        self.target_join_channel = target_join_channel

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.send_message("⚙️ Setting up your voice bloc... / 準備中...", ephemeral=True)
        guild = interaction.guild
        category = interaction.channel.category

        # Format with the speaker emoji to denote a Voice Bloc
        clean_name = f"🔊｜{self.bloc_name.value}"

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, connect=True, speak=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, connect=True, send_messages=True)
        }

        # Create a VOICE channel instead of a text channel
        new_channel = await guild.create_voice_channel(name=clean_name, category=category, overwrites=overwrites)

        rec_embed = discord.Embed(
            title=f"📢 New Bloc: {self.bloc_name.value}",
            description=self.bloc_desc.value if self.bloc_desc.value else "No description provided.",
            color=discord.Color.blue()
        )
        rec_embed.add_field(name="Lead Delegate / 代表", value=interaction.user.mention)
        
        rec_msg = await self.target_join_channel.send(embed=rec_embed, view=BlocJoinLeaveView())

        control_embed = discord.Embed(
            title="🔒 Private Voice & Chat Workspace",
            description=(
                f"Welcome {interaction.user.mention}!\n"
                "Jump into the voice call to negotiate, and use this chat to share links to working documents.\n\n"
                "**If you merge or finish, click below to disband this channel.**\n\n"
                "マージ（統合）または作業が終了した場合は、下のボタンからチャンネルを解散してください。"
            ),
            color=discord.Color.dark_gold()
        )
        
        # Post the message into the Voice Channel's built-in text chat
        control_msg = await new_channel.send(embed=control_embed, view=BlocControlView())

        try:
            supabase.table("mun_blocs").insert({
                "channel_id": str(new_channel.id),
                "creator_id": str(interaction.user.id),
                "rec_msg_id": str(rec_msg.id),
                "rec_channel_id": str(self.target_join_channel.id)
            }).execute()
        except Exception as e:
            print(f"🚨 CLOUD SAVE FAILURE: {e}")
            await interaction.followup.send("⚠️ Warning: Bloc created but database sync failed. / 警告：ブロックは作成されましたが、データベースの同期に失敗しました。", ephemeral=True)

        await interaction.edit_original_response(content=f"✅ Your bloc is ready: {new_channel.mention} / ブロックが作成されました！")

# ---------------------------------------------------------
# 4. THE STATIC SPAWNER BUTTON
# ---------------------------------------------------------
class SetupBlocView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
        self.routing_map = {
            cfg.who_form_bloc_id: cfg.who_join_bloc_id,
            cfg.ecosoc_form_bloc_id: cfg.ecosoc_join_bloc_id,
            cfg.unsc_form_bloc_id: cfg.unsc_join_bloc_id,
            cfg.unep_form_bloc_id: cfg.unep_join_bloc_id,
            cfg.unhcr_form_bloc_id: cfg.unhcr_join_bloc_id,
        }

    @discord.ui.button(label="➕ Form a Bloc / ブロック結成", style=discord.ButtonStyle.blurple, custom_id="start_bloc_btn")
    async def start_bloc(self, interaction: discord.Interaction, button: discord.ui.Button):
        # PREVENT CREATION IF CATEGORY IS LOCKED
        if is_category_locked(interaction.channel.category, interaction.user):
            return await interaction.response.send_message("🛑 **Committee Locked / ロック中:** You cannot create blocs during a lockdown. / 現在委員会がロックされているため、ブロックの作成はできません。", ephemeral=True)

        target_join_id = self.routing_map.get(interaction.channel.id)
        if not target_join_id:
            return await interaction.response.send_message("❌ This channel is not configured for bloc creation. / このチャンネルでのブロック作成は設定されていません。", ephemeral=True)

        target_join_channel = interaction.guild.get_channel(target_join_id)
        await interaction.response.send_modal(CreateBlocModal(target_join_channel))


class CaucusingCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        self.bot.add_view(SetupBlocView(self.bot))
        self.bot.add_view(BlocJoinLeaveView())
        self.bot.add_view(BlocControlView())

async def setup(bot):
    await bot.add_cog(CaucusingCog(bot))