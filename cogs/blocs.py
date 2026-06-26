import discord
from discord.ext import commands
import os
from supabase import create_client, Client
import traceback

# Import your configs
from configs import GuildConfigs
cfg = GuildConfigs()

# Initialize the persistent cloud client
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ---------------------------------------------------------
# 1. THE DISBAND BUTTON (Inside the Private Channel)
# ---------------------------------------------------------
class BlocControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="⛔ Disband Bloc / 解散", style=discord.ButtonStyle.danger, custom_id="disband_bloc_btn")
    async def disband_bloc(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        channel_id = str(interaction.channel.id)

        try:
            # 1. Check database for ownership
            response = supabase.table("mun_blocs").select("*").eq("channel_id", channel_id).execute()
            if not response.data:
                return await interaction.followup.send("❌ Error: Bloc not found in database.", ephemeral=True)
            
            bloc_data = response.data[0]
            
            # Allow creator or staff to disband
            is_staff = any(role.id == cfg.staff_id for role in interaction.user.roles)
            if str(interaction.user.id) != bloc_data["creator_id"] and not is_staff:
                return await interaction.followup.send("⚠️ Only the bloc creator or Staff can disband this bloc.", ephemeral=True)

            # 2. Delete the recruitment message from the join-hub
            try:
                rec_channel = interaction.guild.get_channel(int(bloc_data["rec_channel_id"]))
                if rec_channel:
                    rec_msg = await rec_channel.fetch_message(int(bloc_data["rec_msg_id"]))
                    await rec_msg.delete()
            except Exception as e:
                print(f"Notice: Could not delete recruitment message (already deleted?): {e}")

            # 3. Delete from Supabase
            supabase.table("mun_blocs").delete().eq("channel_id", channel_id).execute()

            # 4. Delete the channel itself
            await interaction.channel.delete(reason=f"Bloc disbanded by {interaction.user.name}")

        except Exception as e:
            print(f"🚨 DISBAND ERROR: {e}")
            await interaction.followup.send("❌ Failed to disband bloc due to a database error.", ephemeral=True)

# ---------------------------------------------------------
# 2. THE JOIN/LEAVE BUTTONS (On the Recruitment Card)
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
        msg_id = str(interaction.message.id)

        try:
            # Look up which channel this button is attached to
            response = supabase.table("mun_blocs").select("*").eq("rec_msg_id", msg_id).execute()
            if not response.data:
                return await interaction.followup.send("❌ This bloc has already been disbanded.", ephemeral=True)

            bloc_data = response.data[0]
            target_channel = interaction.guild.get_channel(int(bloc_data["channel_id"]))
            
            if not target_channel:
                return await interaction.followup.send("❌ Channel no longer exists.", ephemeral=True)

            if join:
                await target_channel.set_permissions(interaction.user, read_messages=True, send_messages=True)
                await interaction.followup.send(f"✅ You joined {target_channel.mention}!", ephemeral=True)
            else:
                if str(interaction.user.id) == bloc_data["creator_id"]:
                    return await interaction.followup.send("⚠️ You are the creator! Use the 'Disband' button inside the channel instead.", ephemeral=True)
                
                await target_channel.set_permissions(interaction.user, overwrite=None)
                await interaction.followup.send("🚪 You have left the bloc.", ephemeral=True)

        except Exception as e:
            print(f"🚨 JOIN/LEAVE ERROR: {e}")
            await interaction.followup.send("❌ A database error occurred.", ephemeral=True)

# ---------------------------------------------------------
# 3. THE CREATION MODAL (Pops up when they click "Form Bloc")
# ---------------------------------------------------------
class CreateBlocModal(discord.ui.Modal, title="Form a New Bloc / ブロック作成"):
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
        await interaction.response.send_message("⚙️ Setting up your bloc... / 準備中...", ephemeral=True)
        guild = interaction.guild
        category = interaction.channel.category

        # 1. Format the channel name securely
        clean_name = f"💬｜{self.bloc_name.value.lower().replace(' ', '-')}"

        # 2. Setup channel overwrites (Hide from everyone, show to creator and bot)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            interaction.user: discord.PermissionOverwrite(read_messages=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }

        # 3. Create Private Text Channel
        new_channel = await guild.create_text_channel(
            name=clean_name,
            category=category,
            overwrites=overwrites
        )

        # 4. Post public recruitment embed in the mapped `#join-bloc` channel
        rec_embed = discord.Embed(
            title=f"📢 New Bloc: {self.bloc_name.value}",
            description=self.bloc_desc.value if self.bloc_desc.value else "No description provided.",
            color=discord.Color.blue()
        )
        rec_embed.add_field(name="Lead Delegate / 代表", value=interaction.user.mention)
        
        rec_msg = await self.target_join_channel.send(embed=rec_embed, view=BlocJoinLeaveView())

        # 5. Post private control panel inside the new workspace
        control_embed = discord.Embed(
            title="🔒 Private Workspace",
            description=(
                f"Welcome {interaction.user.mention}!\n"
                "Share links to working documents here. Other delegates can join via the recruitment hub.\n\n"
                "**If you merge or finish, click below to disband this channel.**"
            ),
            color=discord.Color.dark_gold()
        )
        control_msg = await new_channel.send(embed=control_embed, view=BlocControlView())
        await control_msg.pin() # Pin it so the creator never loses it

        # 6. Save to Supabase
        try:
            supabase.table("mun_blocs").insert({
                "channel_id": str(new_channel.id),
                "creator_id": str(interaction.user.id),
                "rec_msg_id": str(rec_msg.id),
                "rec_channel_id": str(self.target_join_channel.id)
            }).execute()
        except Exception as e:
            print(f"🚨 CLOUD SAVE FAILURE: {e}")
            await interaction.followup.send("⚠️ Warning: Bloc created but database sync failed.", ephemeral=True)

        await interaction.edit_original_response(content=f"✅ Your bloc is ready: {new_channel.mention}")

# ---------------------------------------------------------
# 4. THE STATIC SPAWNER BUTTON (Sits in #form-bloc)
# ---------------------------------------------------------
class SetupBlocView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot
        
        # Map #form-bloc channels directly to their corresponding #join-bloc channels
        self.routing_map = {
            cfg.who_form_bloc_id: cfg.who_join_bloc_id,
            cfg.ecosoc_form_bloc_id: cfg.ecosoc_join_bloc_id,
            cfg.unsc_form_bloc_id: cfg.unsc_join_bloc_id,
            cfg.unep_form_bloc_id: cfg.unep_join_bloc_id,
            cfg.unhcr_form_bloc_id: cfg.unhcr_join_bloc_id,
        }

    @discord.ui.button(label="➕ Form a Bloc / ブロック結成", style=discord.ButtonStyle.blurple, custom_id="start_bloc_btn")
    async def start_bloc(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Figure out which join channel to send the recruitment card to
        target_join_id = self.routing_map.get(interaction.channel.id)
        
        if not target_join_id:
            return await interaction.response.send_message("❌ This channel is not configured for bloc creation.", ephemeral=True)

        target_join_channel = interaction.guild.get_channel(target_join_id)
        
        # Spawn the Modal
        await interaction.response.send_modal(CreateBlocModal(target_join_channel))


class CaucusingCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        # Register all persistent views so they survive bot reboots!
        self.bot.add_view(SetupBlocView(self.bot))
        self.bot.add_view(BlocJoinLeaveView())
        self.bot.add_view(BlocControlView())
        print("🏛️ MUN Caucusing Engine Loaded!")

    @commands.command(name="setup_blocs")
    @commands.has_permissions(administrator=True)
    async def setup_blocs(self, ctx):
        """Run this inside EACH of your 5 #form-bloc channels to spawn the button."""
        embed = discord.Embed(
            title="🏛️ Working Document & Bloc Hub",
            description=(
                "Click the button below to form a new bloc. "
                "A private text channel will be created for you, and a recruitment card will automatically be posted in the Join channel!\n\n"
                "下のボタンをクリックして新しいブロックを結成してください。"
                "専用のプライベートチャンネルが作成され、募集カードが自動的に投稿されます！"
            ),
            color=discord.Color.dark_gold()
        )
        await ctx.send(embed=embed, view=SetupBlocView(self.bot))
        await ctx.message.delete()

async def setup(bot):
    await bot.add_cog(CaucusingCog(bot))