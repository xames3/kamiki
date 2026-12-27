"""\
Kamiki Icons
============

Author: Akshay Mestry <xa@mes3.dev>
Created on: 10 December 2026
Last updated on: 26 December 2026

The icons of Kamiki come from Font Awesome. A site with a kit gets the
Pro icons in its `kamiki.conf.icons.style`::

    kamiki.conf.icons.kit = "https://kit.fontawesome.com/a1b2c3d4e5.js"
    kamiki.conf.icons.style = "duotone"

A site without a kit draws each icon from Font Awesome Free 7.3.1,
which has three styles: brands, regular and solid. A Pro name that
Free doesn't have uses its fallback, else the build stops::

    kamiki.conf.icons.fallbacks = {
        "sparkles": "fa-solid fa-wand-magic-sparkles",
    }

A plugin declares the icon of each of its parts, and the Free icon of
each Pro name in them. The machinery draws each one time, and the
plugin reads `self.icons["dark"]` and its template
`kamiki.appearance.icons.dark`::

    class Appearance(Config):
        icons = {"light": "lightbulb", "dark": "lightbulb-slash"}
        free = {
            "lightbulb": "fa-solid fa-sun",
            "lightbulb-slash": "fa-solid fa-moon",
        }

A site changes the icon of a part by the group and the key::

    kamiki.conf.icons.names = {
        "breadcrumbs.next": "fa-solid fa-chevron-right",
    }

`LANGUAGES` has the icon of each language, by one of its names in
Pygments. A site adds a language or changes its icon::

    kamiki.conf.icons.languages = {"zig": "bolt"}

Each page links the CSS of the kit, or Free from jsDelivr with its
Subresource Integrity hash. `FREE` has the names that each style of
Free draws, with their aliases, so the machinery checks an icon
without the package. The names come from the npm package
@fortawesome/fontawesome-free (MIT, see MIT-fontawesome.txt).
`tox -e icons` reads the latest release and writes `FREE_VERSION`,
`FREE_INTEGRITY` and `FREE` again.
"""

import functools
import re
import types
import typing as t
from urllib.parse import urlsplit

from docutils import nodes
from pygments.lexers import find_lexer_class_by_name
from pygments.lexers import find_lexer_class_for_filename
from pygments.util import ClassNotFound

from kamiki.machinery.config import Config
from kamiki.machinery.config import disabled_fix
from kamiki.machinery.config import groups
from kamiki.machinery.config import instances
from kamiki.machinery.config import off_groups
from kamiki.machinery.config import rule
from kamiki.machinery.config import variable
from kamiki.machinery.contracts import CLASSIC
from kamiki.machinery.contracts import FAMILY_NAMES
from kamiki.machinery.contracts import FAMILY_STYLES
from kamiki.machinery.contracts import STYLE_NAMES
from kamiki.machinery.contracts import Choice
from kamiki.machinery.contracts import Icon
from kamiki.machinery.contracts import ItemError
from kamiki.machinery.contracts import Mapping
from kamiki.machinery.contracts import Text
from kamiki.machinery.contracts import Url
from kamiki.machinery.errors import KamikiError
from kamiki.machinery.errors import inactive
from kamiki.machinery.errors import listed
from kamiki.machinery.errors import repaired
from kamiki.machinery.errors import suggestion
from kamiki.machinery.errors import unknown
from kamiki.machinery.events import on
from kamiki.machinery.templates import NAME
from kamiki.machinery.templates import Values

if t.TYPE_CHECKING:
    from collections.abc import Mapping as AbstractMapping

    from sphinx.application import Sphinx
    from sphinx.config import Config as SphinxConfig

    from kamiki.machinery.errors import Form

STYLES: t.Final[tuple[str, ...]] = (
    *CLASSIC,
    "duotone",
    *(f"duotone {weight}" for weight in CLASSIC),
)
PRO: t.Final[tuple[str, ...]] = ("light", "thin")
REGULAR_FIRST: t.Final[frozenset[str]] = frozenset(("regular", *PRO))
KIT: t.Final[re.Pattern[str]] = re.compile(r"/[A-Za-z0-9]+\.js")
NONE: t.Final[types.MappingProxyType[str, str]] = types.MappingProxyType({})
FREE_VERSION: t.Final[str] = "7.3.1"
FREE_CSS: t.Final[str] = (
    "https://cdn.jsdelivr.net/npm/@fortawesome/fontawesome-free"
    f"@{FREE_VERSION}/css/all.min.css"
)
FREE_INTEGRITY: t.Final[str] = (
    "sha384-qrALq7+6jBOZIQsNnT6xGkMDru64qD6uTlDra39xrt2SoXl4pO3FX6Roz/RpR/BS"
)

FILE: t.Final[str] = "file-lines"
FORMS: t.Final[types.MappingProxyType[str, str]] = types.MappingProxyType(
    {
        "brackets-curly": "fa-solid fa-code",
        "file-xml": "fa-regular fa-file-code",
    }
)
LANGUAGES: t.Final[types.MappingProxyType[str, str]] = types.MappingProxyType(
    {
        "python": "python pycon",
        "js": "javascript jsx",
        "typescript": "typescript tsx",
        "rust": "rust",
        "golang": "go",
        "java": "java",
        "swift": "swift",
        "r-project": "r",
        "php": "php",
        "erlang": "erlang erl",
        "html5": "html",
        "css3-alt": "css",
        "sass": "sass scss",
        "less": "less",
        "markdown": "markdown",
        "docker": "docker",
        "vuejs": "vue",
        "android": "kotlin",
        "gem": "ruby",
        "database": "mysql plpgsql postgresql sql sqlite3",
        "terminal": "bash batch console doscon fish powershell",
        "brackets-curly": "c cpp cuda json objective-c",
        "file-lines": "rst text",
        "file-xml": "xml",
        "list": "ini toml yaml",
    }
)


def words(text: str) -> frozenset[str]:
    """Return the words of a text, which are names of icons.

    :param text: The names, with spaces between them.
    :return: Each name one time.
    """
    return frozenset(text.split())


FREE: t.Final[types.MappingProxyType[str, frozenset[str]]] = (
    types.MappingProxyType(
        {
            "brands": words(
                """
                11ty 42-group 500px a11y-project accessible-icon accusoft adn
                adversal affiliatetheme airbnb algolia alipay amazon amazon-pay
                amilia android angellist angrycreative angular app-store
                app-store-ios apper apple apple-pay arch-linux artstation
                asymmetrik atlassian audible autoprefixer avianex aviato aws
                bandcamp battle-net behance behance-square bgg bilibili
                bimobject bitbucket bitcoin bity black-tie blackberry blogger
                blogger-b bluesky bluetooth bluetooth-b board-game-geek
                bootstrap bots brave brave-reverse btc buffer build-awesome
                buromobelexperte buy-n-large buysellads canadian-maple-leaf
                cash-app cc-amazon-pay cc-amex cc-apple-pay cc-diners-club
                cc-discover cc-jcb cc-mastercard cc-paypal cc-stripe cc-visa
                centercode centos chrome chromecast circle-zulip claude
                cloudflare cloudscale cloudsmith cloudversify cmplid codeberg
                codepen codiepie confluence connectdevelop contao copilot
                cotton-bureau cpanel creative-commons creative-commons-by
                creative-commons-nc creative-commons-nc-eu
                creative-commons-nc-jp creative-commons-nd creative-commons-pd
                creative-commons-pd-alt creative-commons-remix
                creative-commons-sa creative-commons-sampling
                creative-commons-sampling-plus creative-commons-share
                creative-commons-zero critical-role css css3 css3-alt
                cuttlefish d-and-d d-and-d-beyond dailymotion dart-lang
                dashcube debian deezer delicious deploydog deskpro dev
                deviantart devpost dhl diaspora digg digital-ocean discord
                discourse disqus dochub docker dolibarr draft2digital dribbble
                dribbble-square dropbox drupal duolingo dyalog earlybirds ebay
                edge edge-legacy elementor eleventy ello ember empire envira
                erlang ethereum etsy evernote expeditedssl facebook facebook-f
                facebook-messenger facebook-square fantasy-flight-games fedex
                fediverse fedora figma files-pinwheel firefox firefox-browser
                first-order first-order-alt firstdraft flickr flipboard flutter
                fly font-awesome font-awesome-alt font-awesome-flag
                font-awesome-logo-full fonticons fonticons-fi forgejo
                fort-awesome fort-awesome-alt forumbee foursquare
                free-code-camp freebsd fulcrum galactic-republic
                galactic-senate get-pocket gg gg-circle git git-alt git-square
                gitee github github-alt github-square gitkraken gitlab
                gitlab-square gitter glide glide-g globaleaks gofore golang
                goodreads goodreads-g google google-drive google-pay
                google-play google-plus google-plus-g google-plus-square
                google-scholar google-wallet gratipay grav gripfire grunt
                guilded gulp hacker-news hacker-news-square hackerrank hashnode
                hips hire-a-helper hive hooli hornbill hotjar houzz html5
                hubspot hugging-face ideal imdb innosoft instagram
                instagram-square instalod intercom internet-archive
                internet-explorer invision ioxhost itch-io itunes itunes-note
                java jedi-order jenkins jira joget joomla js js-square jsfiddle
                julia jxl kaggle kakao-talk keybase keycdn kickstarter
                kickstarter-k ko-fi korvue kubernetes laravel lastfm
                lastfm-square leanpub leetcode less lets-encrypt letterboxd
                line linkedin linkedin-in linktree linode linux lumon
                lumon-drop lyft magento mailchimp mandalorian markdown mastodon
                matrix mattermost maxcdn mdb medapps medium medium-m medrt
                meetup megaport mendeley meta microblog microsoft mintbit mix
                mixcloud mixer mizuni modx monero napster neos nextcloud
                nfc-directional nfc-symbol nimblr node node-js notion npm ns8
                nutritionix obs-studio obsidian octopus-deploy odnoklassniki
                odnoklassniki-square odysee old-republic openai opencart openid
                openstreetmap opensuse opera optin-monster orcid osi padlet
                page4 pagelines palfed pandora patreon paypal perbyte periscope
                phabricator phoenix-framework phoenix-squadron php pied-piper
                pied-piper-alt pied-piper-hat pied-piper-pp pied-piper-square
                pinterest pinterest-p pinterest-square pix pixelfed pixiv
                playstation postgresql product-hunt pushed python qq quinscape
                quora r-project raspberry-pi ravelry react reacteurope readme
                rebel red-river reddit reddit-alien reddit-square redhat
                rendact renren replyd researchgate resolving rev
                roblox-creator-studio rocketchat rockrms ror rust safari
                salesforce sass scaleway schlix screenpal scribd searchengin
                sellcast sellsy servicestack shirtsinbulk shoelace shopify
                shopware signal-messenger simplybuilt sistrix sith sitrox
                sketch skyatlas skype slack slack-hash slideshare snapchat
                snapchat-ghost snapchat-square solana soundcloud sourcetree
                space-awesome speakap speaker-deck spotify square-behance
                square-bluesky square-build-awesome-stroke square-deskpro
                square-dribbble square-facebook square-figma
                square-font-awesome square-font-awesome-stroke square-git
                square-github square-gitlab square-google-plus
                square-hacker-news square-instagram square-js
                square-kickstarter square-lastfm square-letterboxd
                square-linkedin square-odnoklassniki square-pied-piper
                square-pinterest square-reddit square-snapchat square-steam
                square-threads square-tumblr square-twitter square-upwork
                square-viadeo square-vimeo square-web-awesome
                square-web-awesome-stroke square-whatsapp square-x-twitter
                square-xing square-youtube squarespace stack-exchange
                stack-overflow stackpath staylinked steam steam-square
                steam-symbol sticker-mule storybook strava stripe stripe-s
                stubber studiovinari stumbleupon stumbleupon-circle substack
                superpowers supple supportnow suse svelte swift symfony
                symfonycasts tailwind-css teamspeak telegram telegram-plane
                tencent-weibo tesla tex the-red-yeti themeco themeisle
                think-peaks threads threema tidal tiktok tor-browser
                trade-federation trello tumblr tumblr-square twitch twitter
                twitter-square typescript typo3 uber ubuntu uikit ultralytics
                ultralytics-hub ultralytics-yolo umbraco uncharted uniregistry
                unison unity unreal-engine unsplash untappd ups upwork usb usps
                ussunnah vaadin venmo venmo-v viacoin viadeo viadeo-square
                viber vim vimeo vimeo-square vimeo-v vine visual-studio vk vnv
                vsco vuejs w3c watchman-monitoring waze web-awesome webflow
                weebly weibo weixin whatsapp whatsapp-square whmcs wikipedia-w
                windows wirsindhandwerk wix wizards-of-the-coast wodu
                wolf-pack-battalion wordpress wordpress-simple wpbeginner
                wpexplorer wpforms wpressr wsh x-twitter xbox xing xing-square
                xmpp xrp xrpl y-combinator yahoo yammer yandex
                yandex-international yarn yelp yoast youtube youtube-shorts
                youtube-square zhihu zoom zulip
                """
            ),
            "regular": words(
                """
                address-book address-card alarm-clock angry
                arrow-alt-circle-down arrow-alt-circle-left
                arrow-alt-circle-right arrow-alt-circle-up bar-chart bell
                bell-slash bookmark building calendar calendar-alt
                calendar-check calendar-days calendar-minus calendar-plus
                calendar-times calendar-xmark camera camera-alt
                caret-square-down caret-square-left caret-square-right
                caret-square-up chart-bar check-circle check-square
                chess-bishop chess-king chess-knight chess-pawn chess-queen
                chess-rook circle circle-check circle-dot circle-down
                circle-left circle-pause circle-play circle-question
                circle-right circle-stop circle-up circle-user circle-xmark
                clipboard clock clock-four clone closed-captioning cloud
                comment comment-alt comment-dots commenting comments compass
                contact-book contact-card copy copyright credit-card
                credit-card-alt dizzy dot-circle drivers-license edit envelope
                envelope-open eye eye-slash face-angry face-dizzy face-flushed
                face-frown face-frown-open face-grimace face-grin
                face-grin-beam face-grin-beam-sweat face-grin-hearts
                face-grin-squint face-grin-squint-tears face-grin-stars
                face-grin-tears face-grin-tongue face-grin-tongue-squint
                face-grin-tongue-wink face-grin-wide face-grin-wink face-kiss
                face-kiss-beam face-kiss-wink-heart face-laugh face-laugh-beam
                face-laugh-squint face-laugh-wink face-meh face-meh-blank
                face-rolling-eyes face-sad-cry face-sad-tear face-smile
                face-smile-beam face-smile-wink face-surprise face-tired file
                file-alt file-archive file-audio file-clipboard file-code
                file-excel file-image file-lines file-pdf file-powerpoint
                file-text file-video file-word file-zipper flag floppy-disk
                flushed folder folder-blank folder-closed folder-open
                font-awesome font-awesome-flag font-awesome-logo-full frown
                frown-open futbol futbol-ball gem grimace grin grin-alt
                grin-beam grin-beam-sweat grin-hearts grin-squint
                grin-squint-tears grin-stars grin-tears grin-tongue
                grin-tongue-squint grin-tongue-wink grin-wink hand
                hand-back-fist hand-lizard hand-paper hand-peace
                hand-point-down hand-point-left hand-point-right hand-point-up
                hand-pointer hand-rock hand-scissors hand-spock handshake
                handshake-alt handshake-simple hard-drive hdd headphones
                headphones-alt headphones-simple heart home home-alt
                home-lg-alt hospital hospital-alt hospital-wide hourglass
                hourglass-2 hourglass-empty hourglass-half house id-badge
                id-card image images keyboard kiss kiss-beam kiss-wink-heart
                laugh laugh-beam laugh-squint laugh-wink lemon life-ring
                lightbulb list-alt map meh meh-blank meh-rolling-eyes message
                minus-square money-bill-1 money-bill-alt moon newspaper
                note-sticky object-group object-ungroup paper-plane paste
                pause-circle pen-to-square play-circle plus-square
                question-circle rectangle-list rectangle-times rectangle-xmark
                registered sad-cry sad-tear save share-from-square share-square
                smile smile-beam smile-wink snowflake soccer-ball square
                square-caret-down square-caret-left square-caret-right
                square-caret-up square-check square-full square-minus
                square-plus star star-half star-half-alt star-half-stroke
                sticky-note stop-circle sun surprise thumbs-down thumbs-up
                times-circle times-rectangle tired trash-alt trash-can truck
                user user-alt user-circle user-large vcard window-close
                window-maximize window-minimize window-restore xmark-circle
                """
            ),
            "solid": words(
                """
                0 1 2 3 4 5 6 7 8 9 a ad add address-book address-card adjust
                air-freshener alarm-clock align-center align-justify align-left
                align-right allergies ambulance
                american-sign-language-interpreting anchor anchor-circle-check
                anchor-circle-exclamation anchor-circle-xmark anchor-lock
                angle-double-down angle-double-left angle-double-right
                angle-double-up angle-down angle-left angle-right angle-up
                angles-down angles-left angles-right angles-up angry ankh
                apple-alt apple-whole aquarius archive archway area-chart aries
                arrow-alt-circle-down arrow-alt-circle-left
                arrow-alt-circle-right arrow-alt-circle-up arrow-circle-down
                arrow-circle-left arrow-circle-right arrow-circle-up arrow-down
                arrow-down-1-9 arrow-down-9-1 arrow-down-a-z arrow-down-long
                arrow-down-short-wide arrow-down-up-across-line
                arrow-down-up-lock arrow-down-wide-short arrow-down-z-a
                arrow-left arrow-left-long arrow-left-rotate arrow-pointer
                arrow-right arrow-right-arrow-left arrow-right-from-bracket
                arrow-right-from-file arrow-right-long arrow-right-rotate
                arrow-right-to-bracket arrow-right-to-city arrow-right-to-file
                arrow-rotate-back arrow-rotate-backward arrow-rotate-forward
                arrow-rotate-left arrow-rotate-right arrow-trend-down
                arrow-trend-up arrow-turn-down arrow-turn-up arrow-up
                arrow-up-1-9 arrow-up-9-1 arrow-up-a-z arrow-up-from-bracket
                arrow-up-from-ground-water arrow-up-from-water-pump
                arrow-up-long arrow-up-right-dots arrow-up-right-from-square
                arrow-up-short-wide arrow-up-wide-short arrow-up-z-a arrows
                arrows-alt arrows-alt-h arrows-alt-v arrows-down-to-line
                arrows-down-to-people arrows-h arrows-left-right
                arrows-left-right-to-line arrows-rotate arrows-spin
                arrows-split-up-and-left arrows-to-circle arrows-to-dot
                arrows-to-eye arrows-turn-right arrows-turn-to-dots
                arrows-up-down arrows-up-down-left-right arrows-up-to-line
                arrows-v asl-interpreting assistive-listening-systems asterisk
                at atlas atom audio-description austral-sign automobile award b
                baby baby-carriage backspace backward backward-fast
                backward-step bacon bacteria bacterium bag-shopping bahai
                baht-sign balance-scale balance-scale-left balance-scale-right
                ban ban-smoking band-aid bandage bangladeshi-taka-sign bank
                bar-chart barcode bars bars-progress bars-staggered baseball
                baseball-ball baseball-bat-ball basket-shopping basketball
                basketball-ball bath bathtub battery battery-0 battery-2
                battery-3 battery-4 battery-5 battery-car battery-empty
                battery-full battery-half battery-quarter
                battery-three-quarters bed bed-pulse beer beer-mug-empty bell
                bell-concierge bell-slash bezier-curve bible bicycle biking
                binoculars biohazard birthday-cake bitcoin-sign blackboard
                blender blender-phone blind blog bold bolt bolt-lightning bomb
                bone bong book book-atlas book-bible book-bookmark book-dead
                book-journal-whills book-medical book-open book-open-reader
                book-quran book-reader book-skull book-tanakh bookmark
                border-all border-none border-style border-top-left bore-hole
                bottle-droplet bottle-water bowl-food bowl-rice bowling-ball
                box box-archive box-open box-tissue boxes boxes-alt
                boxes-packing boxes-stacked braille brain brazilian-real-sign
                bread-slice bridge bridge-circle-check
                bridge-circle-exclamation bridge-circle-xmark bridge-lock
                bridge-water briefcase briefcase-clock briefcase-medical
                broadcast-tower broom broom-ball brush bucket bug bug-slash
                bugs building building-circle-arrow-right building-circle-check
                building-circle-exclamation building-circle-xmark
                building-columns building-flag building-lock building-ngo
                building-shield building-un building-user building-wheat
                bullhorn bullseye burger burn burst bus bus-alt bus-side
                bus-simple business-time c cab cable-car cake cake-candles
                calculator calendar calendar-alt calendar-check calendar-day
                calendar-days calendar-minus calendar-plus calendar-times
                calendar-week calendar-xmark camera camera-alt camera-retro
                camera-rotate campground cancel cancer candy-cane cannabis
                capricorn capsules car car-alt car-battery car-burst car-crash
                car-on car-rear car-side car-tunnel caravan caret-down
                caret-left caret-right caret-square-down caret-square-left
                caret-square-right caret-square-up caret-up carriage-baby
                carrot cart-arrow-down cart-flatbed cart-flatbed-suitcase
                cart-plus cart-shopping cash-register cat cedi-sign cent-sign
                certificate chain chain-broken chain-slash chair chalkboard
                chalkboard-teacher chalkboard-user champagne-glasses
                charging-station chart-area chart-bar chart-column
                chart-diagram chart-gantt chart-line chart-pie chart-simple
                check check-circle check-double check-square check-to-slot
                cheese chess chess-bishop chess-board chess-king chess-knight
                chess-pawn chess-queen chess-rook chevron-circle-down
                chevron-circle-left chevron-circle-right chevron-circle-up
                chevron-down chevron-left chevron-right chevron-up child
                child-combatant child-dress child-reaching child-rifle children
                church circle circle-arrow-down circle-arrow-left
                circle-arrow-right circle-arrow-up circle-check
                circle-chevron-down circle-chevron-left circle-chevron-right
                circle-chevron-up circle-dollar-to-slot circle-dot circle-down
                circle-exclamation circle-h circle-half-stroke circle-info
                circle-left circle-minus circle-nodes circle-notch circle-pause
                circle-play circle-plus circle-question circle-radiation
                circle-right circle-stop circle-up circle-user circle-xmark
                city clapperboard clinic-medical clipboard clipboard-check
                clipboard-list clipboard-question clipboard-user clock
                clock-four clock-rotate-left clone close closed-captioning
                closed-captioning-slash cloud cloud-arrow-down cloud-arrow-up
                cloud-bolt cloud-download cloud-download-alt cloud-meatball
                cloud-moon cloud-moon-rain cloud-rain cloud-showers-heavy
                cloud-showers-water cloud-sun cloud-sun-rain cloud-upload
                cloud-upload-alt clover cny cocktail code code-branch
                code-commit code-compare code-fork code-merge code-pull-request
                coffee cog cogs coins colon-sign columns comment comment-alt
                comment-dollar comment-dots comment-medical comment-nodes
                comment-slash comment-sms commenting comments comments-dollar
                compact-disc compass compass-drafting compress compress-alt
                compress-arrows-alt computer computer-mouse concierge-bell
                contact-book contact-card cookie cookie-bite copy copyright
                couch cow credit-card credit-card-alt crop crop-alt crop-simple
                cross crosshairs crow crown crutch cruzeiro-sign cube cubes
                cubes-stacked cut cutlery d dashboard database deaf deafness
                dedent delete-left democrat desktop desktop-alt dharmachakra
                diagnoses diagram-next diagram-predecessor diagram-project
                diagram-successor diamond diamond-turn-right dice dice-d20
                dice-d6 dice-five dice-four dice-one dice-six dice-three
                dice-two digging digital-tachograph directions disease display
                divide dizzy dna dog dollar dollar-sign dolly dolly-box
                dolly-flatbed donate dong-sign door-closed door-open dot-circle
                dove down-left-and-up-right-to-center down-long download
                drafting-compass dragon draw-polygon drivers-license droplet
                droplet-slash drum drum-steelpan drumstick-bite dumbbell
                dumpster dumpster-fire dungeon e ear-deaf ear-listen earth
                earth-africa earth-america earth-americas earth-asia
                earth-europe earth-oceania edit egg eject elevator ellipsis
                ellipsis-h ellipsis-v ellipsis-vertical envelope
                envelope-circle-check envelope-open envelope-open-text
                envelope-square envelopes-bulk equals eraser ethernet eur euro
                euro-sign exchange exchange-alt exclamation exclamation-circle
                exclamation-triangle expand expand-alt expand-arrows-alt
                explosion external-link external-link-alt external-link-square
                external-link-square-alt eye eye-dropper eye-dropper-empty
                eye-low-vision eye-slash eyedropper f face-angry face-dizzy
                face-flushed face-frown face-frown-open face-grimace face-grin
                face-grin-beam face-grin-beam-sweat face-grin-hearts
                face-grin-squint face-grin-squint-tears face-grin-stars
                face-grin-tears face-grin-tongue face-grin-tongue-squint
                face-grin-tongue-wink face-grin-wide face-grin-wink face-kiss
                face-kiss-beam face-kiss-wink-heart face-laugh face-laugh-beam
                face-laugh-squint face-laugh-wink face-meh face-meh-blank
                face-rolling-eyes face-sad-cry face-sad-tear face-smile
                face-smile-beam face-smile-wink face-surprise face-tired fan
                fast-backward fast-forward faucet faucet-drip fax feather
                feather-alt feather-pointed feed female ferry fighter-jet file
                file-alt file-archive file-arrow-down file-arrow-up file-audio
                file-circle-check file-circle-exclamation file-circle-minus
                file-circle-plus file-circle-question file-circle-xmark
                file-clipboard file-code file-contract file-csv file-download
                file-edit file-excel file-export file-fragment file-half-dashed
                file-image file-import file-invoice file-invoice-dollar
                file-lines file-medical file-medical-alt file-pdf file-pen
                file-powerpoint file-prescription file-shield file-signature
                file-text file-upload file-video file-waveform file-word
                file-zipper fill fill-drip film film-alt film-simple filter
                filter-circle-dollar filter-circle-xmark fingerprint fire
                fire-alt fire-burner fire-extinguisher fire-flame-curved
                fire-flame-simple first-aid fish fish-fins fist-raised flag
                flag-checkered flag-usa flask flask-vial floppy-disk
                florin-sign flushed folder folder-blank folder-closed
                folder-minus folder-open folder-plus folder-tree font
                font-awesome font-awesome-flag font-awesome-logo-full football
                football-ball forward forward-fast forward-step franc-sign frog
                frown frown-open funnel-dollar futbol futbol-ball g gamepad
                gas-pump gauge gauge-high gauge-med gauge-simple
                gauge-simple-high gauge-simple-med gavel gbp gear gears gem
                gemini genderless ghost gift gifts glass-cheers glass-martini
                glass-martini-alt glass-water glass-water-droplet glass-whiskey
                glasses globe globe-africa globe-americas globe-asia
                globe-europe globe-oceania golf-ball golf-ball-tee gopuram
                graduation-cap greater-than greater-than-equal grid-horizontal
                grid-vertical grimace grin grin-alt grin-beam grin-beam-sweat
                grin-hearts grin-squint grin-squint-tears grin-stars grin-tears
                grin-tongue grin-tongue-squint grin-tongue-wink grin-wink grip
                grip-horizontal grip-lines grip-lines-vertical grip-vertical
                group-arrows-rotate guarani-sign guitar gun h h-square
                hamburger hammer hamsa hand hand-back-fist hand-dots hand-fist
                hand-holding hand-holding-dollar hand-holding-droplet
                hand-holding-hand hand-holding-heart hand-holding-medical
                hand-holding-usd hand-holding-water hand-lizard
                hand-middle-finger hand-paper hand-peace hand-point-down
                hand-point-left hand-point-right hand-point-up hand-pointer
                hand-rock hand-scissors hand-sparkles hand-spock handcuffs
                hands hands-american-sign-language-interpreting
                hands-asl-interpreting hands-bound hands-bubbles hands-clapping
                hands-helping hands-holding hands-holding-child
                hands-holding-circle hands-praying hands-wash handshake
                handshake-alt handshake-alt-slash handshake-angle
                handshake-simple handshake-simple-slash handshake-slash
                hanukiah hard-drive hard-hat hard-of-hearing hashtag hat-cowboy
                hat-cowboy-side hat-hard hat-wizard haykal hdd head-side-cough
                head-side-cough-slash head-side-mask head-side-virus header
                heading headphones headphones-alt headphones-simple headset
                heart heart-broken heart-circle-bolt heart-circle-check
                heart-circle-exclamation heart-circle-minus heart-circle-plus
                heart-circle-xmark heart-crack heart-music-camera-bolt
                heart-pulse heartbeat helicopter helicopter-symbol
                helmet-safety helmet-un heptagon hexagon hexagon-nodes
                hexagon-nodes-bolt highlighter hiking hill-avalanche
                hill-rockslide hippo history hockey-puck holly-berry home
                home-alt home-lg home-lg-alt home-user horse horse-head
                hospital hospital-alt hospital-symbol hospital-user
                hospital-wide hot-tub hot-tub-person hotdog hotel hourglass
                hourglass-1 hourglass-2 hourglass-3 hourglass-empty
                hourglass-end hourglass-half hourglass-start house
                house-chimney house-chimney-crack house-chimney-medical
                house-chimney-user house-chimney-window house-circle-check
                house-circle-exclamation house-circle-xmark house-crack
                house-damage house-fire house-flag house-flood-water
                house-flood-water-circle-arrow-right house-laptop house-lock
                house-medical house-medical-circle-check
                house-medical-circle-exclamation house-medical-circle-xmark
                house-medical-flag house-signal house-tsunami house-user
                hryvnia hryvnia-sign hurricane i i-cursor ice-cream icicles
                icons id-badge id-card id-card-alt id-card-clip igloo ils image
                image-portrait images inbox indent indian-rupee
                indian-rupee-sign industry infinity info info-circle inr
                institution italic j jar jar-wheat jedi jet-fighter
                jet-fighter-up joint journal-whills jpy jug-detergent k kaaba
                key keyboard khanda kip-sign kiss kiss-beam kiss-wink-heart
                kit-medical kitchen-set kiwi-bird krw l ladder-water
                land-mine-on landmark landmark-alt landmark-dome landmark-flag
                language laptop laptop-code laptop-file laptop-house
                laptop-medical lari-sign laugh laugh-beam laugh-squint
                laugh-wink layer-group leaf left-long left-right legal lemon
                leo less-than less-than-equal level-down level-down-alt
                level-up level-up-alt libra life-ring lightbulb line-chart
                lines-leaning link link-slash lira-sign list list-1-2 list-alt
                list-check list-dots list-numeric list-ol list-squares list-ul
                litecoin-sign location location-arrow location-crosshairs
                location-dot location-pin location-pin-lock lock lock-open
                locust long-arrow-alt-down long-arrow-alt-left
                long-arrow-alt-right long-arrow-alt-up long-arrow-down
                long-arrow-left long-arrow-right long-arrow-up lotus low-vision
                luggage-cart lungs lungs-virus m magic magic-wand-sparkles
                magnet magnifying-glass magnifying-glass-arrow-right
                magnifying-glass-chart magnifying-glass-dollar
                magnifying-glass-location magnifying-glass-minus
                magnifying-glass-plus mail-bulk mail-forward mail-reply
                mail-reply-all male manat-sign map map-location
                map-location-dot map-marked map-marked-alt map-marker
                map-marker-alt map-pin map-signs marker mars mars-and-venus
                mars-and-venus-burst mars-double mars-stroke mars-stroke-h
                mars-stroke-right mars-stroke-up mars-stroke-v martini-glass
                martini-glass-citrus martini-glass-empty mask mask-face
                mask-ventilator masks-theater mattress-pillow maximize medal
                medkit meh meh-blank meh-rolling-eyes memory menorah mercury
                message meteor microchip microphone microphone-alt
                microphone-alt-slash microphone-lines microphone-lines-slash
                microphone-slash microscope mill-sign minimize minus
                minus-circle minus-square mitten mobile mobile-alt
                mobile-android mobile-android-alt mobile-button mobile-phone
                mobile-retro mobile-screen mobile-screen-button mobile-vibrate
                money-bill money-bill-1 money-bill-1-wave money-bill-alt
                money-bill-transfer money-bill-trend-up money-bill-wave
                money-bill-wave-alt money-bill-wheat money-bills money-check
                money-check-alt money-check-dollar monument moon mortar-board
                mortar-pestle mosque mosquito mosquito-net motorcycle mound
                mountain mountain-city mountain-sun mouse mouse-pointer mug-hot
                mug-saucer multiply museum music n naira-sign navicon
                network-wired neuter newspaper non-binary not-equal notdef
                note-sticky notes-medical o object-group object-ungroup octagon
                oil-can oil-well om otter outdent p pager paint-brush
                paint-roller paintbrush palette pallet panorama paper-plane
                paperclip parachute-box paragraph parking passport
                pastafarianism paste pause pause-circle paw peace pen pen-alt
                pen-clip pen-fancy pen-nib pen-ruler pen-square pen-to-square
                pencil pencil-alt pencil-ruler pencil-square pentagon
                people-arrows people-arrows-left-right people-carry
                people-carry-box people-group people-line people-pulling
                people-robbery people-roof pepper-hot percent percentage person
                person-arrow-down-to-line person-arrow-up-from-line
                person-biking person-booth person-breastfeeding person-burst
                person-cane person-chalkboard person-circle-check
                person-circle-exclamation person-circle-minus
                person-circle-plus person-circle-question person-circle-xmark
                person-digging person-dots-from-line person-dress
                person-dress-burst person-drowning person-falling
                person-falling-burst person-half-dress person-harassing
                person-hiking person-military-pointing person-military-rifle
                person-military-to-person person-praying person-pregnant
                person-rays person-rifle person-running person-shelter
                person-skating person-skiing person-skiing-nordic
                person-snowboarding person-swimming person-through-window
                person-walking person-walking-arrow-loop-left
                person-walking-arrow-right
                person-walking-dashed-line-arrow-right person-walking-luggage
                person-walking-with-cane peseta-sign peso-sign phone phone-alt
                phone-flip phone-slash phone-square phone-square-alt
                phone-volume photo-film photo-video picture-in-picture
                pie-chart piggy-bank pills ping-pong-paddle-ball pisces
                pizza-slice place-of-worship plane plane-arrival
                plane-circle-check plane-circle-exclamation plane-circle-xmark
                plane-departure plane-lock plane-slash plane-up plant-wilt
                plate-wheat play play-circle plug plug-circle-bolt
                plug-circle-check plug-circle-exclamation plug-circle-minus
                plug-circle-plus plug-circle-xmark plus plus-circle plus-minus
                plus-square podcast poll poll-h poo poo-bolt poo-storm poop
                portrait pound-sign power-off pray praying-hands prescription
                prescription-bottle prescription-bottle-alt
                prescription-bottle-medical print procedures project-diagram
                pump-medical pump-soap puzzle-piece q qrcode question
                question-circle quidditch quidditch-broom-ball quote-left
                quote-left-alt quote-right quote-right-alt quran r radiation
                radiation-alt radio rainbow random ranking-star receipt
                record-vinyl rectangle-ad rectangle-list rectangle-times
                rectangle-xmark recycle redo redo-alt refresh registered remove
                remove-format reorder repeat reply reply-all republican
                restroom retweet ribbon right-from-bracket right-left
                right-long right-to-bracket ring rmb road road-barrier
                road-bridge road-circle-check road-circle-exclamation
                road-circle-xmark road-lock road-spikes robot rocket
                rod-asclepius rod-snake rotate rotate-back rotate-backward
                rotate-forward rotate-left rotate-right rouble route rss
                rss-square rub ruble ruble-sign rug ruler ruler-combined
                ruler-horizontal ruler-vertical running rupee rupee-sign
                rupiah-sign s sack-dollar sack-xmark sad-cry sad-tear
                sagittarius sailboat satellite satellite-dish save
                scale-balanced scale-unbalanced scale-unbalanced-flip school
                school-circle-check school-circle-exclamation
                school-circle-xmark school-flag school-lock scissors scorpio
                screwdriver screwdriver-wrench scroll scroll-torah sd-card
                search search-dollar search-location search-minus search-plus
                section seedling septagon server shapes share share-alt
                share-alt-square share-from-square share-nodes share-square
                sheet-plastic shekel shekel-sign sheqel sheqel-sign shield
                shield-alt shield-blank shield-cat shield-dog shield-halved
                shield-heart shield-virus ship shipping-fast shirt shoe-prints
                shop shop-lock shop-slash shopping-bag shopping-basket
                shopping-cart shower shrimp shuffle shuttle-space shuttle-van
                sign sign-hanging sign-in sign-in-alt sign-language sign-out
                sign-out-alt signal signal-5 signal-perfect signature signing
                signs-post sim-card single-quote-left single-quote-right sink
                sitemap skating skiing skiing-nordic skull skull-crossbones
                slash sleigh sliders sliders-h smile smile-beam smile-wink smog
                smoking smoking-ban sms snowboarding snowflake snowman snowplow
                soap soccer-ball socks solar-panel sort sort-alpha-asc
                sort-alpha-desc sort-alpha-down sort-alpha-down-alt
                sort-alpha-up sort-alpha-up-alt sort-amount-asc
                sort-amount-desc sort-amount-down sort-amount-down-alt
                sort-amount-up sort-amount-up-alt sort-asc sort-desc sort-down
                sort-numeric-asc sort-numeric-desc sort-numeric-down
                sort-numeric-down-alt sort-numeric-up sort-numeric-up-alt
                sort-up spa space-shuttle spaghetti-monster-flying spell-check
                spider spinner spiral splotch spoon spray-can
                spray-can-sparkles sprout square square-arrow-up-right
                square-binary square-caret-down square-caret-left
                square-caret-right square-caret-up square-check square-envelope
                square-full square-h square-minus square-nfi square-parking
                square-pen square-person-confined square-phone
                square-phone-flip square-plus square-poll-horizontal
                square-poll-vertical square-root-alt square-root-variable
                square-rss square-share-nodes square-up-right square-virus
                square-xmark staff-aesculapius staff-snake stairs stamp stapler
                star star-and-crescent star-half star-half-alt star-half-stroke
                star-of-david star-of-life step-backward step-forward
                sterling-sign stethoscope sticky-note stop stop-circle
                stopwatch stopwatch-20 store store-alt store-alt-slash
                store-slash stream street-view strikethrough stroopwafel
                subscript subtract subway suitcase suitcase-medical
                suitcase-rolling sun sun-plant-wilt superscript surprise
                swatchbook swimmer swimming-pool synagogue sync sync-alt
                syringe t t-shirt table table-cells table-cells-column-lock
                table-cells-large table-cells-row-lock table-cells-row-unlock
                table-columns table-list table-tennis table-tennis-paddle-ball
                tablet tablet-alt tablet-android tablet-button
                tablet-screen-button tablets tachograph-digital tachometer
                tachometer-alt tachometer-alt-average tachometer-alt-fast
                tachometer-average tachometer-fast tag tags tanakh tape tarp
                tarp-droplet tasks tasks-alt taurus taxi teeth teeth-open
                teletype television temperature-0 temperature-1 temperature-2
                temperature-3 temperature-4 temperature-arrow-down
                temperature-arrow-up temperature-down temperature-empty
                temperature-full temperature-half temperature-high
                temperature-low temperature-quarter temperature-three-quarters
                temperature-up tenge tenge-sign tent tent-arrow-down-to-line
                tent-arrow-left-right tent-arrow-turn-left tent-arrows-down
                tents terminal text-height text-slash text-width th th-large
                th-list theater-masks thermometer thermometer-0 thermometer-1
                thermometer-2 thermometer-3 thermometer-4 thermometer-empty
                thermometer-full thermometer-half thermometer-quarter
                thermometer-three-quarters thumb-tack thumb-tack-slash
                thumbs-down thumbs-up thumbtack thumbtack-slash thunderstorm
                ticket ticket-alt ticket-simple timeline times times-circle
                times-rectangle times-square tint tint-slash tired toggle-off
                toggle-on toilet toilet-paper toilet-paper-alt
                toilet-paper-blank toilet-paper-slash toilet-portable
                toilets-portable toolbox tools tooth torah torii-gate tornado
                tower-broadcast tower-cell tower-observation tractor trademark
                traffic-light trailer train train-subway train-tram tram
                transgender transgender-alt trash trash-alt trash-arrow-up
                trash-can trash-can-arrow-up trash-restore trash-restore-alt
                tree tree-city triangle-circle-square triangle-exclamation
                trophy trowel trowel-bricks truck truck-arrow-right
                truck-droplet truck-fast truck-field truck-field-un truck-front
                truck-loading truck-medical truck-monster truck-moving
                truck-pickup truck-plane truck-ramp-box try tshirt tty
                turkish-lira turkish-lira-sign turn-down turn-up tv tv-alt u
                umbrella umbrella-beach underline undo undo-alt
                universal-access university unlink unlock unlock-alt
                unlock-keyhole unsorted up-down up-down-left-right up-long
                up-right-and-down-left-from-center up-right-from-square upload
                usd user user-alt user-alt-slash user-astronaut user-check
                user-circle user-clock user-cog user-doctor user-edit
                user-friends user-gear user-graduate user-group user-injured
                user-large user-large-slash user-lock user-md user-minus
                user-ninja user-nurse user-pen user-plus user-secret
                user-shield user-slash user-tag user-tie user-times user-xmark
                users users-between-lines users-cog users-gear users-line
                users-rays users-rectangle users-slash users-viewfinder
                utensil-spoon utensils v van-shuttle vault vcard vector-polygon
                venus venus-double venus-mars vest vest-patches vial
                vial-circle-check vial-virus vials video video-camera
                video-slash vihara virgo virus virus-covid virus-covid-slash
                virus-slash viruses voicemail volcano volleyball
                volleyball-ball volume volume-control-phone volume-down
                volume-high volume-low volume-medium volume-mute volume-off
                volume-times volume-up volume-xmark vote-yea vr-cardboard w
                walkie-talkie walking wallet wand-magic wand-magic-sparkles
                wand-sparkles warehouse warning water water-ladder wave-square
                web-awesome weight weight-hanging weight-scale wheat-alt
                wheat-awn wheat-awn-circle-exclamation wheelchair
                wheelchair-alt wheelchair-move whiskey-glass wifi wifi-3
                wifi-strong wind window-close window-maximize window-minimize
                window-restore wine-bottle wine-glass wine-glass-alt
                wine-glass-empty won won-sign worm wrench x x-ray xmark
                xmark-circle xmark-square xmarks-lines y yen yen-sign yin-yang
                z zap
                """
            ),
        }
    )
)


class km_glyph(nodes.inline):
    """An icon in the text, which the stylesheet draws in its span."""


class Kit(Url):
    """The address of a Font Awesome kit.

    The address is `https://kit.fontawesome.com/`, the name of the kit
    and `.js`, for example
    `https://kit.fontawesome.com/a1b2c3d4e5.js`.

    :param keywords: The rules of `Url`, other than `schemes`.
    """

    def __init__(self, **keywords: t.Any) -> None:
        """Take only https addresses."""
        super().__init__(schemes=("https",), **keywords)

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the address of the kit."""
        address = super().check(value, form)
        parts = urlsplit(address)
        if (
            parts.netloc != "kit.fontawesome.com"
            or parts.query
            or parts.fragment
            or not KIT.fullmatch(parts.path)
        ):
            raise ValueError(
                "expected a kit such as"
                f" {form('https://kit.fontawesome.com/a1b2c3d4e5.js')}, got"
                f" {form(value)} instead"
            )
        return address


class Free(Icon):
    """An icon that Font Awesome Free draws, as a fallback is."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the icon and check that Free has it."""
        icon = super().check(value, form)
        families, style, name, _ = split(icon)
        if style is None and only_brand(name):
            style = "brands"
        if free(nearest(families, style), name) is None:
            raise ValueError(refusal(name, form))
        return icon


class PartIcon(Icon):
    """The icon that a site gives a part, or "" for no icon."""

    def check(self, value: t.Any, form: Form = repr) -> str:
        """Read the icon. Only a key in `blank` can be empty."""
        return "" if value == "" else super().check(value, form)


class Icons(Config):
    """The icons of the site.

    :cvar style: The style of an icon that names no style. Without a
        kit, it selects between the solid and regular icons of Free.
        `light` and `thin` need a kit.
    :cvar kit: The Font Awesome kit, or `KAMIKI_ICONS_KIT`.
    :cvar names: The icons that the site gives to the parts, by the
        group and the key of the part, for example
        `breadcrumbs.next`.
    :cvar fallbacks: The Free icon of each Pro name, for a site without
        a kit.
    :cvar languages: The icons that the site gives to languages, by a
        name of the language, for example `py`.
    :cvar marks: The drawn icon of each language, by its first name in
        Pygments. The empty name has the plain file.
    """

    style = Choice(*STYLES, default="regular")
    kit = Kit(environ=True)
    names = Mapping(Text(), PartIcon(), default={})
    fallbacks = Mapping(Text(), Free(), default={})
    languages = Mapping(Text(), Icon(), default={})
    marks: t.ClassVar[dict[str, str]] = {}

    @rule("style", "kit")
    def pro(self) -> str | None:
        """Refuse a style of Pro without a kit."""
        if self.style in PRO and not self.kit:
            return (
                f"expected a kit for {self.style!r}, got none instead. Set"
                f" kamiki.conf.icons.kit or {variable('icons', 'kit')}"
            )
        return None

    @rule("names")
    def parts(self) -> None:
        """Check that each key of `names` is a part of an active class.

        :raises ItemError: For a key of a plugin that is off, an
            unknown key or no icon for a part that must have one.
        """
        known = {
            f"{group}.{key}": cls
            for group, cls in groups.items()
            for key in cls.spec.icons
        }
        for key, icon in self.names.items():
            group, _, part = key.rpartition(".")
            if plugin := off_groups.get(group):
                raise ItemError(key, inactive("a part", plugin))
            if key not in known:
                raise ItemError(
                    key,
                    unknown(
                        "a part with an icon", key, known, fix=disabled_fix()
                    ),
                    unknown=True,
                )
            if icon == "" and part not in known[key].spec.blank:
                empty = [
                    f"{group}.{part}"
                    for group, cls in groups.items()
                    for part in cls.spec.blank
                ]
                only = f"Only {listed(empty)}" if empty else "No part"
                raise ItemError(
                    key,
                    f"expected an icon, got '' instead. {only} can be empty",
                )

    @rule("names", "fallbacks", "kit")
    def drawn(self) -> None:
        """Check that the site can draw each icon of `names`.

        :raises ItemError: For an icon that the site can't draw.
        """
        for key, icon in self.names.items():
            if icon == "":
                continue
            cls = groups.get(key.rpartition(".")[0])
            try:
                self.draw(icon, cls.spec.free if cls else NONE)
            except ValueError as error:
                raise ItemError(key, error) from None

    @rule("languages", "fallbacks", "kit")
    def drawn_languages(self) -> None:
        """Check that the site can draw each icon of `languages`.

        :raises ItemError: For an icon that the site can't draw.
        """
        for name, icon in self.languages.items():
            try:
                self.draw(icon, FORMS)
            except ValueError as error:
                raise ItemError(name, error) from None

    @on("config-inited", priority=110)
    def draw_languages(self, _app: Sphinx, _config: SphinxConfig) -> None:
        """Draw the icon of each language one time.

        An icon of the site has priority over the icon of Kamiki, also
        for another name of the same language.

        :param _app: The Sphinx application.
        :param _config: The Sphinx configuration.
        """
        icons = {
            canonical(name): icon
            for icon, names in LANGUAGES.items()
            for name in names.split()
        }
        icons |= {
            canonical(name): icon for name, icon in self.languages.items()
        }
        self.marks.clear()
        self.marks.update(
            {name: self.draw(icon, FORMS) for name, icon in icons.items()}
        )
        self.marks[""] = self.draw(FILE)

    @on("config-inited", priority=110)
    def draw_parts(self, _app: Sphinx, _config: SphinxConfig) -> None:
        """Draw the icons of each active class one time.

        The site instance of the class keeps them, so a plugin reads
        `self.icons["next"]` and a template
        `kamiki.breadcrumbs.icons.next`.
        Without a kit, a default icon takes its form in
        `kamiki.conf.icons.fallbacks`, else in `free`, also when Free
        has its name. An icon from `kamiki.conf.icons.names` stays as
        the site wrote it.

        :param _app: The Sphinx application.
        :param _config: The Sphinx configuration.
        :raises KamikiError: For a class whose icons a site without a
            kit can't draw.
        """
        for group, cls in groups.items():
            spec = cls.spec
            if not spec.icons:
                continue
            check_free(cls)
            drawn = {}
            for key, icon in spec.icons.items():
                given = self.names.get(f"{group}.{key}")
                if given is None and not self.kit:
                    given = self.form(icon, spec.free)
                given = icon if given is None else given
                drawn[key] = given and self.draw(given, spec.free)
            vars(instances[group])["icons"] = Values(
                f"{NAME}.{group}.icons", drawn
            )

    @property
    def stylesheet(self) -> str:
        """Return the CSS of the kit, else the CSS of Free."""
        return self.kit.removesuffix(".js") + ".css" if self.kit else FREE_CSS

    @property
    def integrity(self) -> str:
        """Return the hash of the CSS of Free, or nothing for a kit."""
        return "" if self.kit else FREE_INTEGRITY

    def form(self, icon: str, forms: AbstractMapping[str, str]) -> str | None:
        """Return the Free form of an icon, else nothing.

        :param icon: The icon, as `Icon` reads it.
        :param forms: The Free icon of each name, from the `free` of
            the class that draws the icon.
        :return: The form in `kamiki.conf.icons.fallbacks`, else in
            `forms`, by the name of the icon with or without `fa-`.
        """
        name = split(icon)[2]
        return next(
            (
                each[key]
                for each in (self.fallbacks, forms)
                for key in (name, f"fa-{name}")
                if key in each
            ),
            None,
        )

    def language(self, name: str, file: str = "") -> str:
        """Return the classes of the icon of a language.

        :param name: The language, by a name that Pygments knows, for
            example `py`.
        :param file: The name of the file, for a language that has no
            icon, for example `setup.cfg` for a diff, defaults to `""`.
        :return: The icon of the language, else that of the file, else
            a plain file.
        """
        for each in (canonical(name), language_of(file)):
            if each and each in self.marks:
                return self.marks[each]
        return self.marks[""]

    def draw(self, icon: str, forms: AbstractMapping[str, str] = NONE) -> str:
        """Return the classes of an icon, as the site can draw it.

        With a kit, an icon without a style gets the style of the site.
        Without a kit, it's the Free icon in the nearest style, else
        its fallback in `kamiki.conf.icons.fallbacks`, else in `forms`.
        With `style = "solid"` and no kit::

            icons.draw("fa-house")  # fa-solid fa-house
            icons.draw("fa-jelly fa-house")  # fa-regular fa-house
            icons.draw("fa-python")  # fa-brands fa-python

        :param icon: The icon, as `Icon` reads it.
        :param forms: The Free icon of each Pro name, from the `free`
            of the class that draws the icon, defaults to `NONE`.
        :return: The classes of the icon.
        :raises ValueError: For an icon that Free doesn't have and that
            has no fallback, on a site without a kit.
        """
        families, style, name, extras = split(icon)
        style = style or self.default(families, name)
        if style and style.startswith("duotone") and not families:
            families = ["fa-duotone"]
            style = style.partition(" ")[2] or "solid"
        if self.kit:
            styles = [f"fa-{style}"] if style else []
            return " ".join([*families, *styles, f"fa-{name}", *extras])
        found = free(nearest(families, style), name)
        if found is None:
            fallback = self.form(name, forms)
            if fallback is None:
                message = refusal(name)
                if not message.endswith("?"):
                    message += (
                        ". Set kamiki.conf.icons.kit or"
                        f" {variable('icons', 'kit')} for Pro icons, or add"
                        " one to kamiki.conf.icons.fallbacks"
                    )
                raise ValueError(message)
            found = self.draw(fallback)
        return " ".join([found, *extras])

    def default(self, families: list[str], name: str) -> str | None:
        """Return the style of an icon that names no style.

        :param families: The families of the icon.
        :param name: The name of the icon without `fa-`.
        :return: For no family, the style of the site, or `brands` for
            a name that is only a brand. For `fa-classic`, the style of
            the site. For a Pro+ pack, its one style, for example
            `regular` for `fa-jelly`. Else nothing, because a short
            family such as `fad` has its style, and Font Awesome draws
            `fa-sharp` in `solid`.
        """
        style: str = self.style
        if not families:
            return "brands" if only_brand(name) else style
        family, fixed = FAMILY_NAMES[families[0]]
        if family == "classic":
            return style
        styles = FAMILY_STYLES[family]
        return styles[0] if not fixed and len(styles) == 1 else None


@functools.cache
def canonical(name: str) -> str:
    """Return the one name of a language that has more than one.

    :param name: A name, for example `py3`.
    :return: The first name in Pygments, for example `python`, or the
        same name for a language that Pygments doesn't have.
    """
    try:
        return str(find_lexer_class_by_name(name.lower()).aliases[0])
    except ClassNotFound:
        return name.lower()


@functools.cache
def language_of(file: str) -> str | None:
    """Return the language of a file, or nothing for an unknown file.

    :param file: The name of the file, for example `xsnumpy/_core.py`.
    :return: The first name of the language in Pygments, or `None`.
    """
    lexer = find_lexer_class_for_filename(file)
    return str(lexer.aliases[0]) if lexer and lexer.aliases else None


def split(icon: str) -> tuple[list[str], str | None, str, list[str]]:
    """Return the parts of an icon.

    :param icon: The icon, as `Icon` reads it, for example
        `fa-sharp fa-solid fa-plus fa-spin`.
    :return: The families (`fa-sharp`), the style without `fa-`
        (`solid`) or nothing, the name without `fa-` (`plus`) and the
        sizes and animations (`fa-spin`).
    """
    parts = icon.split()
    families: list[str] = []
    while len(parts) > 1 and parts[0] in FAMILY_NAMES:
        families.append(parts.pop(0))
    style = None
    if len(parts) > 1 and parts[0] in STYLE_NAMES:
        style = STYLE_NAMES[parts.pop(0)]
    name, *extras = parts
    return families, style, name.removeprefix("fa-"), extras


def nearest(families: list[str], style: str | None) -> str:
    """Return the style of Free that is nearest to an icon.

    :param families: The families of the icon.
    :param style: The style of the icon, or nothing.
    :return: The style for no family or `fa-classic`, the one style of
        a Pro+ pack, else `solid`, as for `fa-sharp`.
    """
    family = FAMILY_NAMES[families[0]][0] if families else "classic"
    if family == "classic":
        return style or "solid"
    styles = FAMILY_STYLES[family]
    return styles[0] if len(styles) == 1 else "solid"


def free(style: str, name: str) -> str | None:
    """Return the classes of the Free icon of a name, if Free has it.

    :param style: The style that the icon asks for.
    :param name: The name of the icon without `fa-`.
    :return: The icon in the style when Free has it, else in the other
        style of Free.
    """
    if style == "brands":
        return f"fa-brands fa-{name}" if name in FREE["brands"] else None
    order = ("solid", "regular")
    if style in REGULAR_FIRST:
        order = ("regular", "solid")
    for each in order:
        if name in FREE[each]:
            return f"fa-{each} fa-{name}"
    return None


def only_brand(name: str) -> bool:
    """Return whether a name is a brand and no other icon of Free.

    :param name: The name of the icon without `fa-`.
    :return: Whether Free has it only in its brands.
    """
    return name in FREE["brands"] and not (
        name in FREE["solid"] or name in FREE["regular"]
    )


def refusal(name: str, form: Form = repr) -> str:
    """Return why Font Awesome Free can't draw an icon.

    :param name: The name of the icon without `fa-`.
    :param form: How a name shows in the message, defaults to `repr`.
    :return: The message, with the closest Free name if one is near.
    """
    names = [f"fa-{each}" for style in FREE.values() for each in style]
    near = suggestion(f"fa-{name}", names, form)
    got = form(f"fa-{name}")
    return repaired(
        f"expected an icon of Font Awesome Free, got {got} instead", near
    )


def check_free(cls: type[Config]) -> None:
    """Check that a site without a kit can draw the icons of a class.

    :param cls: The class, which declares `icons` and `free`.
    :raises KamikiError: For a value of `free` that Free doesn't draw,
        or an icon that Free doesn't draw and that isn't in `free`.
    """
    spec = cls.spec
    for key, icon in spec.free.items():
        try:
            Free().check(icon)
        except ValueError as error:
            raise KamikiError(
                f"{cls.__name__}: free[{key!r}]: {error}", *spec.place
            ) from None
    for key, icon in spec.icons.items():
        name = split(icon)[2]
        if name in spec.free or f"fa-{name}" in spec.free:
            continue
        try:
            Free().check(icon)
        except ValueError:
            raise KamikiError(
                f"{cls.__name__}: icons[{key!r}]: expected an icon of Font"
                f" Awesome Free or one in free, got {icon!r} instead",
                *spec.place,
            ) from None
